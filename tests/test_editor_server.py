"""Focused security and lifecycle checks for the loopback visual-editor bridge."""
from __future__ import annotations

from copy import deepcopy
import http.client
import json
from pathlib import Path
import threading
import unittest
from unittest.mock import patch

from _support import workspace
from weavem.editor_server import EditorHTTPServer, _ui_directory
from weavem.config import resolve_project


class _Process:
    pid = 999999

    def poll(self):
        return None

    def wait(self, timeout=None):
        raise __import__("subprocess").TimeoutExpired("worker", timeout)


class EditorServerTests(unittest.TestCase):
    def setUp(self):
        self.raw = workspace()
        root = Path(self.raw.__enter__()) / "project"
        root.mkdir()
        task = root / "tasks" / "echo"
        task.mkdir(parents=True)
        (task / "task.toml").write_text(
            '[task]\ntask_id="editor.echo"\nversion="1.0.0"\nsource="implementation.py"\nexport="run"\n',
            encoding="utf-8")
        (task / "implementation.py").write_text("def run(value): return value\n", encoding="utf-8")
        (root / "weavem.toml").write_text(
            "[weavem]\nwork_dir = '.artifacts'\n[tasks.echo]\npath = 'tasks/echo'\n", encoding="utf-8")
        self.task_key = "local:" + str((task / "task.toml").resolve())
        from weavem.editor_flows import save_flow
        self.graph = {"kind": "weavem.graph", "schema": 1, "name": "demo",
                      "nodes": [{"id": "echo", "taskKey": self.task_key, "parameters": {"value": "ok"}}],
                      "edges": []}
        self.flow = save_flow("demo", self.graph, None, None, root)
        ui = root / "ui"
        ui.mkdir()
        (ui / "index.html").write_text("<div>editor test fixture</div>", encoding="utf-8")
        (ui / "asset.js").write_text("console.log('fixture')", encoding="utf-8")
        self.server = EditorHTTPServer(("127.0.0.1", 0), resolve_project(root), _ui_directory(ui))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self._close)

    def _close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.raw.__exit__(None, None, None)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        combined = {"Host": f"127.0.0.1:{self.server.server_port}"}
        combined.update(headers or {})
        if body is not None:
            combined.setdefault("Content-Type", "application/json")
            body = json.dumps(body)
        connection.request(method, path, body=body, headers=combined)
        response = connection.getresponse()
        result = response.status, response.read()
        connection.close()
        return result

    def session(self):
        status, raw = self.request("GET", "/api/session")
        self.assertEqual(200, status)
        return json.loads(raw)

    def run_request(self):
        return {"flowName": "demo", "revision": self.flow["revision"], "params": {}}

    def save_request(self, **updates):
        body = {"graph": self.flow["graph"], "layout": self.flow["layout"],
                "expectedRevision": self.flow["revision"]} | updates
        status, payload = self.request("POST", "/api/flows/demo", body,
                                       headers={"X-Weavem-Token": self.server.token})
        return status, json.loads(payload)

    def test_graph_review_is_write_free_and_apply_preserves_authored_bytes(self):
        from weavem.editor_flows import open_flow
        root = self.server.project.root
        source = root / "flows/demo.py"
        metadata = root / "flows/demo.toml"
        original = ('"""Résumé from regular Python."""\r\nfrom weavem import flow, task\r\n'
                    'repeat = task("echo")  # supplied by this project\r\n\r\n'
                    '@flow\r\ndef demo():\r\n'
                    '    first = repeat(value={"clé": "voilà"})  # preserve this\r\n'
                    '    spare = repeat(value=5)  # unrelated\r\n'
                    '    selected = repeat(\r\n        value=first["clé"],  # use one field\r\n'
                    '    )\r\n    return {"spare": spare, "selected": selected}\r\n').encode()
        source.write_bytes(original)
        original_metadata = metadata.read_bytes().replace(b"\n", b"\r\n") + b"# kept\r\n"
        metadata.write_bytes(original_metadata)
        self.flow = open_flow("demo", root)
        graph = deepcopy(self.flow["graph"])
        graph["edges"][0]["source"] = "spare"
        del graph["edges"][0]["sourcePath"]
        draft = {"graph": graph, "layout": {"zoom": 2}}
        inode = metadata.stat().st_ino
        files = set(source.parent.iterdir())
        status, review = self.save_request(mode="review", **draft)
        self.assertEqual(200, status, review)
        self.assertTrue(review["allowed"])
        self.assertEqual(["flows/demo.py", "flows/demo.layout.json"], [change["path"] for change in review["changes"]])
        self.assertIn('value=first["clé"]', review["changes"][0]["diff"])
        self.assertEqual(original, source.read_bytes())
        self.assertEqual(files, set(source.parent.iterdir()))
        status, error = self.save_request(**draft)
        self.assertEqual((409, "review_required"), (status, error["code"]))
        status, error = self.save_request(graph=graph, layout={"zoom": 3}, reviewToken=review["reviewToken"])
        self.assertEqual((409, "stale_review"), (status, error["code"]))
        status, saved = self.save_request(**draft, reviewToken=review["reviewToken"])
        self.assertEqual(200, status, saved)
        self.assertEqual(review["source"].encode(), source.read_bytes())
        self.assertIn(b"value=spare,  # use one field\r\n", source.read_bytes())
        self.assertIn(b"first = repeat(value={", source.read_bytes())
        self.assertIn('"""Résumé from regular Python."""\r\n'.encode(), source.read_bytes())
        self.assertEqual(original_metadata, metadata.read_bytes())
        self.assertEqual(inode, metadata.stat().st_ino)
        self.assertNotEqual(self.flow["revision"], saved["revision"])
        status, error = self.save_request(**draft, reviewToken=review["reviewToken"])
        self.assertEqual((409, "stale_revision", saved["revision"]),
                         (status, error["code"], error["currentRevision"]))

    def test_cross_root_aliases_are_disclosed_and_block_only_source_writes(self):
        import os
        from weavem.editor_flows import open_flow
        root = self.server.project.root
        flows = root / "flows"
        secondary = root / "secondary"
        secondary.mkdir()
        config = root / "weavem.toml"
        config.write_text(config.read_text().replace("[weavem]\n", '[weavem]\nflow_paths=["flows", "secondary"]\n'))
        source = flows / "demo.py"
        metadata = flows / "demo.toml"
        layout = flows / "demo.layout.json"
        layout.write_bytes(b'{ "keep": true }\n')
        self.flow = open_flow("demo", root)
        graph = deepcopy(self.flow["graph"])
        graph["nodes"][0]["parameters"]["value"] = "edited"
        status, reviewed = self.save_request(graph=graph, mode="review", layout={"changed": True})
        self.assertEqual(200, status, reviewed)

        os.link(source, secondary / "same_inode.py")
        (secondary / "other_name.py").symlink_to(source)
        text = metadata.read_text()
        (flows / "same.py").symlink_to(source)
        (flows / "same.toml").write_text(text.replace("demo.py", "same.py"))
        (secondary / "hard_link.toml").write_text(text.replace("demo.py", "same_inode.py"))
        (secondary / "symbolic.toml").write_text(text.replace("demo.py", "other_name.py"))
        paths = {path: path.read_bytes() for path in (source, metadata, layout)}
        for updates in ({"mode": "review"}, {"reviewToken": reviewed["reviewToken"]}):
            status, refused = self.save_request(graph=graph, layout={"changed": True}, **updates)
            self.assertEqual((409, "shared_source"), (status, refused["code"]))
            self.assertEqual(["demo", "hard_link", "same", "symbolic"], refused["affectedFlows"])
            self.assertNotIn("reviewToken", refused)
            self.assertEqual(paths, {path: path.read_bytes() for path in paths})

        inodes = source.stat().st_ino, metadata.stat().st_ino
        status, saved = self.save_request(layout={"changed": True})
        self.assertEqual(200, status, saved)
        self.assertEqual(inodes, (source.stat().st_ino, metadata.stat().st_ino))
        self.assertEqual(paths[source], source.read_bytes())
        self.assertEqual(paths[metadata], metadata.read_bytes())
        self.assertNotEqual(self.flow["revision"], saved["revision"])

    def test_unsupported_literal_edit_leaves_inline_comment_and_all_bytes(self):
        from weavem.editor_flows import open_flow
        root = self.server.project.root
        source = root / "flows/demo.py"
        original = source.read_bytes().replace(b"value='ok'", b'value=[1,  # leave this here\n        2]')
        source.write_bytes(original)
        self.flow = open_flow("demo", root)
        graph = deepcopy(self.flow["graph"])
        graph["nodes"][0]["parameters"]["value"] = [5]
        status, refused = self.save_request(mode="review", graph=graph, layout={"zoom": 2})
        self.assertEqual((422, "unsupported_edit"), (status, refused["code"]))
        self.assertEqual(self.flow["revision"], refused["currentRevision"])
        self.assertIn("comment", refused["error"])
        self.assertEqual(original, source.read_bytes())
        self.assertFalse((source.parent / "demo.layout.json").exists())

    def test_apply_rechecks_affected_flows_immediately_before_replacement(self):
        from weavem import authoring
        root = self.server.project.root / "flows"
        source = root / "demo.py"
        metadata = root / "demo.toml"
        original = source.read_bytes(), metadata.read_bytes()
        graph = deepcopy(self.flow["graph"])
        graph["nodes"][0]["parameters"]["value"] = "changed"
        candidate = {"graph": graph, "layout": {"zoom": 2}}
        status, review = self.save_request(mode="review", **candidate)
        self.assertEqual(200, status, review)
        real_stage = authoring._stage

        def append_sidecar(path, contents):
            staged = real_stage(path, contents)
            if path.name == ".weavem-authoring-demo.journal":
                (root / "late.toml").write_bytes(original[1])
            return staged

        with patch.object(authoring, "_stage", side_effect=append_sidecar):
            status, refused = self.save_request(reviewToken=review["reviewToken"], **candidate)
        self.assertEqual((409, "shared_source"), (status, refused["code"]))
        self.assertEqual(["demo", "late"], refused["affectedFlows"])
        self.assertEqual(original, (source.read_bytes(), metadata.read_bytes()))
        self.assertFalse((root / "demo.layout.json").exists())
        self.assertFalse((root / ".weavem-authoring-demo.journal").exists())

    def test_default_assets_are_package_owned_not_checkout_dist(self):
        package = self.server.project.root / 'fake-package'
        (package / '_ui').mkdir(parents=True)
        (package / '_ui/index.html').write_text('packaged')
        with patch('weavem.editor_server.__file__', str(package / 'editor_server.py')):
            self.assertEqual(package / '_ui', _ui_directory(None))
            (package / '_ui/index.html').unlink()
            with self.assertRaisesRegex(ValueError, 'packaged editor assets are missing'):
                _ui_directory(None)

    def test_session_uses_token_and_api_rejects_missing_token(self):
        session = self.session()
        self.assertEqual(str(self.server.project.root), session["project"])
        self.assertEqual(__import__("sys").executable, session["environment"]["pythonExecutable"])
        self.assertTrue(session["environment"]["pythonVersion"])
        self.assertTrue(session["environment"]["weavemVersion"])
        status, _ = self.request("GET", "/api/runs/nope")
        self.assertEqual(401, status)

    def test_session_exposes_static_parameter_hints_without_importing_task_code(self):
        source = self.server.project.root / "tasks" / "echo" / "implementation.py"
        source.write_text(
            "raise RuntimeError('must not be imported')\n"
            "def run(text: str, count: int = 2, enabled: bool = False, thing=object()):\n    return text\n",
            encoding="utf-8",
        )
        hint = self.session()["parameterHints"][self.task_key]
        self.assertEqual("source", hint["origin"])
        self.assertEqual(
            ["text", "count", "enabled", "thing"], [item["name"] for item in hint["parameters"]]
        )
        self.assertTrue(hint["parameters"][0]["required"])
        self.assertEqual(2, hint["parameters"][1]["defaultValue"])
        self.assertFalse(hint["parameters"][2]["defaultValue"])
        self.assertEqual("<dynamic default>", hint["parameters"][3]["defaultDisplay"])

    def test_unresolvable_signature_does_not_break_catalog(self):
        source = self.server.project.root / "tasks" / "echo" / "implementation.py"
        source.write_text("def run(first, /, second, *extra): return second\n", encoding="utf-8")
        session = self.session()
        self.assertNotIn(self.task_key, session["parameterHints"])
        self.assertTrue(session["metadata"]["tasks"])

    def test_metadata_supplements_an_unannotated_source_and_rebound_exports_fall_back(self):
        task = self.server.project.root / "tasks" / "echo"
        (task / "task.toml").write_text(
            '[task]\ntask_id="editor.echo"\nversion="1.0.0"\nsource="implementation.py"\nexport="run"\ninputs=["text: str", "enabled: bool"]\n',
            encoding="utf-8",
        )
        (task / "implementation.py").write_text("def run(text, enabled=False): return text\n", encoding="utf-8")
        hint = self.session()["parameterHints"][self.task_key]
        self.assertEqual("string", hint["parameters"][0]["kind"])
        self.assertEqual("boolean", hint["parameters"][1]["kind"])
        (task / "implementation.py").write_text("def run(text): return text\nrun = other\n", encoding="utf-8")
        fallback = self.session()["parameterHints"][self.task_key]
        self.assertEqual("metadata", fallback["origin"])

    def test_session_lists_saved_project_flows_without_running_them(self):
        session = self.session()
        self.assertEqual(["demo"], [item["name"] for item in session["flows"]])
        self.assertFalse(self.server.runs._runs)

    def test_open_saved_flow_requires_token(self):
        self.assertEqual(401, self.request("GET", "/api/flows/demo")[0])
        token = self.session()["token"]
        status, raw = self.request("GET", "/api/flows/demo", headers={"X-Weavem-Token": token})
        self.assertEqual(200, status)
        self.assertTrue(json.loads(raw)["editable"])

    def test_rejects_bad_host_cross_origin_and_path_escape(self):
        status, _ = self.request("GET", "/api/session", headers={"Host": "example.test"})
        self.assertEqual(400, status)
        status, _ = self.request("GET", "/api/session", headers={"Origin": "https://example.test"})
        self.assertEqual(403, status)
        status, _ = self.request("GET", "/../../pyproject.toml")
        self.assertEqual(404, status)

    def test_mutation_requires_json_token_and_size_limit(self):
        token = self.session()["token"]
        headers = {"X-Weavem-Token": token}
        status, _ = self.request("POST", "/api/runs", {}, headers=headers)
        self.assertEqual(400, status)
        status, _ = self.request("POST", "/api/runs", {"graph": {}}, headers={**headers, "Origin": "http://wrong"})
        self.assertEqual(403, status)
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        connection.putrequest("POST", "/api/runs")
        connection.putheader("Host", f"127.0.0.1:{self.server.server_port}")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", str(5 * 1024 * 1024 + 1))
        connection.putheader("X-Weavem-Token", token)
        connection.endheaders()  # The server rejects from headers; do not send 5 MiB.
        response = connection.getresponse()
        self.assertEqual(413, response.status)
        response.read()
        connection.close()

    def test_only_one_active_run_and_cancel_terminates_its_group(self):
        token = self.session()["token"]
        graph = {"kind": "weavem.graph", "schema": 1, "name": "Echo",
                 "nodes": [{"id": "echo", "taskKey": self.task_key, "parameters": {"value": "ok"}}],
                 "edges": []}
        headers = {"X-Weavem-Token": token}
        with patch("weavem.editor_server.subprocess.Popen", return_value=_Process()) as spawn, \
                patch("weavem.editor_server.os.killpg") as kill:
            status, raw = self.request("POST", "/api/runs", self.run_request(), headers=headers)
            self.assertEqual(202, status)
            run_id = json.loads(raw)["runId"]
            self.assertEqual(409, self.request("POST", "/api/runs", self.run_request(), headers=headers)[0])
            status, raw = self.request("POST", f"/api/runs/{run_id}/cancel", {}, headers=headers)
            self.assertEqual(200, status)
            state = json.loads(raw)
            self.assertEqual("cancelled", state["status"])
            self.assertEqual("skipped", state["nodes"]["echo"]["status"])
            self.assertGreaterEqual(kill.call_count, 1)
            environment = spawn.call_args.kwargs["env"]
            self.assertTrue(Path(environment["PYTHONPATH"].split(":", 1)[0]).is_absolute())

    def test_exited_active_worker_is_refreshed_before_a_new_post(self):
        token = self.session()["token"]
        graph = {"kind": "weavem.graph", "schema": 1, "name": "Echo",
                 "nodes": [{"id": "echo", "taskKey": self.task_key, "parameters": {"value": "ok"}}],
                 "edges": []}
        first, second = _Process(), _Process()
        with patch("weavem.editor_server.subprocess.Popen", side_effect=[first, second]):
            self.assertEqual(202, self.request("POST", "/api/runs", self.run_request(), headers={"X-Weavem-Token": token})[0])
            first.poll = lambda: 0
            # No status polling occurs between these POSTs; start() refreshes it.
            self.assertEqual(202, self.request("POST", "/api/runs", self.run_request(), headers={"X-Weavem-Token": token})[0])

    def test_cancel_preserves_terminal_worker_event_that_already_exited(self):
        token = self.session()["token"]
        graph = {"kind": "weavem.graph", "schema": 1, "name": "Echo",
                 "nodes": [{"id": "echo", "taskKey": self.task_key, "parameters": {"value": "ok"}}],
                 "edges": []}
        process = _Process()
        with patch("weavem.editor_server.subprocess.Popen", return_value=process), \
                patch("weavem.editor_server.os.killpg") as kill:
            _, raw = self.request("POST", "/api/runs", self.run_request(), headers={"X-Weavem-Token": token})
            run_id = json.loads(raw)["runId"]
            run = self.server.runs._runs[run_id]
            run.events_path.write_text('{"type":"run","status":"completed"}\n', encoding="utf-8")
            process.poll = lambda: 0
            status, raw = self.request("POST", f"/api/runs/{run_id}/cancel", {},
                                       headers={"X-Weavem-Token": token})
            self.assertEqual(200, status)
            self.assertEqual("completed", json.loads(raw)["status"])
            kill.assert_not_called()

    def test_cancel_preserves_terminal_event_while_worker_cleans_up(self):
        token = self.session()["token"]
        graph = {"kind": "weavem.graph", "schema": 1, "name": "Echo",
                 "nodes": [{"id": "echo", "taskKey": self.task_key, "parameters": {"value": "ok"}}],
                 "edges": []}
        process = _Process()  # poll() remains None, simulating Prefect cleanup.
        with patch("weavem.editor_server.subprocess.Popen", return_value=process), \
                patch("weavem.editor_server.os.killpg") as kill:
            _, raw = self.request("POST", "/api/runs", self.run_request(), headers={"X-Weavem-Token": token})
            run_id = json.loads(raw)["runId"]
            run = self.server.runs._runs[run_id]
            run.nodes["echo"] = {"status": "completed", "preview": "ok"}
            run.events_path.write_text('{"type":"run","status":"completed"}\n', encoding="utf-8")
            status, raw = self.request("POST", f"/api/runs/{run_id}/cancel", {},
                                       headers={"X-Weavem-Token": token})
            self.assertEqual(200, status)
            state = json.loads(raw)
            self.assertEqual("completed", state["status"])
            self.assertEqual("completed", state["nodes"]["echo"]["status"])
            kill.assert_called()

    def test_invalid_graph_schema_does_not_start_a_worker(self):
        token = self.session()["token"]
        invalid = {"flowName": "demo", "revision": self.flow["revision"], "params": []}
        with patch("weavem.editor_server.subprocess.Popen") as spawn:
            self.assertEqual(400, self.request("POST", "/api/runs", invalid,
                                               headers={"X-Weavem-Token": token})[0])
            spawn.assert_not_called()

    def test_worker_exit_without_terminal_event_is_never_success(self):
        token = self.session()["token"]
        graph = {"kind": "weavem.graph", "schema": 1, "name": "Echo",
                 "nodes": [{"id": "echo", "taskKey": self.task_key, "parameters": {"value": "ok"}}],
                 "edges": []}
        process = _Process()
        with patch("weavem.editor_server.subprocess.Popen", return_value=process):
            _, raw = self.request("POST", "/api/runs", self.run_request(), headers={"X-Weavem-Token": token})
            run_id = json.loads(raw)["runId"]
            process.poll = lambda: 0
            state = self.server.runs.state(run_id)
            self.assertEqual("failed", state["status"])
            self.assertEqual("skipped", state["nodes"]["echo"]["status"])
            self.assertIn("without a terminal event", state["error"])

    def test_static_spa_and_missing_asset(self):
        status, body = self.request("GET", "/")
        self.assertEqual(200, status)
        self.assertIn(b"<div", body)
        self.assertEqual(404, self.request("GET", "/missing.js")[0])

    def test_spa_fallback_cannot_follow_a_symlink_outside_the_ui_root(self):
        outside = self.server.ui_dir.parent / "private.html"
        outside.write_text("private content", encoding="utf-8")
        index = self.server.ui_dir / "index.html"
        index.unlink()
        index.symlink_to(outside)
        status, body = self.request("GET", "/nested/editor")
        self.assertEqual(404, status)
        self.assertNotIn(b"private content", body)


if __name__ == "__main__":
    unittest.main()
