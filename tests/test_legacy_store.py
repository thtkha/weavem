"""A consumer with only a schema-1 store can still run its exact releases."""
from __future__ import annotations

from contextlib import chdir, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import unittest

from _support import workspace
from test_store_runtime import stage
from weavem.bindings import manifest_digest
from weavem.contracts import IntegrityError, StoreError
from weavem.flow_contracts import FlowManifest
from weavem.flows import load_flow
from weavem.store import LocalStore


class LegacyStoreTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(workspace("legacy-store-")))
        self.store = LocalStore(self.root / "task-store")
        # Stage a pre-existing store directly, without today's builder or publisher.
        tag = sys.implementation.cache_tag
        task_id = "legacy.scale"
        for version, multiplier in (("1.0", 2), ("2.0", 3)):
            stage(self.store.root / task_id / version / tag, task_id, version,
                  f"def run(value): return value * {multiplier}\n".encode())
        self.pinned = self.store.resolve(task_id, "1.0").manifest_path
        self.original = self.pinned.read_bytes()
        pin = {"alias": "scale", "task_id": task_id, "version": "1.0",
               "manifest_sha256": sha256(self.original).hexdigest()}
        source = (b'from weavem import flow, task\nscale = task("scale")\n'
                  b'@flow\ndef report(value): return scale.submit(value).result()\n')
        digest = sha256(source).hexdigest()
        leaf = "_weavem_flow_" + digest
        manifest = FlowManifest(1, "flow", "legacy.report", "1.0", leaf, "report",
                                leaf + ".py", digest, len(source), tag,
                                sysconfig.get_platform(), (pin,))
        release = self.store.root / "_flows" / manifest.flow_id / manifest.version / tag
        release.mkdir(parents=True)
        (release / manifest.artifact_name).write_bytes(source)
        (release / "manifest.json").write_bytes(manifest.to_json_bytes())

    def test_python_and_cli_run_the_same_pinned_prefect_flow_without_an_author(self):
        from prefect import Flow
        from prefect.testing.utilities import prefect_test_harness
        from weavem import task

        self.assertEqual(list(self.root.iterdir()), [self.store.root])
        self.assertEqual(1, json.loads(self.original)["schema"])
        self.assertEqual(sha256(self.original).hexdigest(), manifest_digest(self.pinned))
        report = load_flow("legacy.report", "1.0", store=self.store)
        self.assertIsInstance(report, Flow)
        with prefect_test_harness():
            state = report(21, return_state=True)
            self.assertTrue(state.is_completed())
            self.assertEqual(42, state.result())
        self.assertEqual(63, task("legacy.scale", "2.0", store=self.store).fn(21))
        result = subprocess.run(
            [sys.executable, "-I", "-m", "weavem", "flow", "run", "legacy.report==1.0",
             "--release", "--store", str(self.store.root), "--params", '{"value": 21}'],
            cwd=self.root, env={**os.environ, "PREFECT_HOME": str(self.root / "prefect")},
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(42, json.loads(result.stdout))
        self.assertEqual(self.original, self.pinned.read_bytes())

    def test_cached_flow_rechecks_manifest_pin_and_never_uses_another_version(self):
        report = load_flow("legacy.report", "1.0", store=self.store)
        changed = json.loads(self.original) | {"description": "changed after publication"}
        self.pinned.write_text(json.dumps(changed))
        with self.assertRaisesRegex(IntegrityError, "pinned flow dependency differs"):
            report.fn(21)
        self.pinned.unlink()
        with self.assertRaises(StoreError):
            report.fn(21)

    def test_unrelated_flows_symlink_does_not_disable_store_consumers(self):
        from weavem import task
        from weavem.cli import main
        from weavem.contracts import ContractError
        from weavem.flows import load_local_flow

        consumer = self.root / "consumer"
        consumer.mkdir()
        external = self.root / "external"
        external.mkdir()
        (consumer / "flows").symlink_to(external, target_is_directory=True)
        (consumer / "weavem.toml").write_text(
            '[tasks.scale]\nrelease="legacy.scale==1.0"\n'
            f'source="{self.store.root}"\nmanifest_sha256="{manifest_digest(self.pinned)}"\n'
        )
        with chdir(consumer):
            self.assertEqual(14, task("legacy.scale", "1.0", store=self.store.root).fn(7))
            self.assertEqual(14, task("scale").fn(7))
            self.assertEqual("report", load_flow("legacy.report", "1.0", store=self.store.root).name)
            with redirect_stdout(StringIO()) as output:
                status = main(["task", "info", "legacy.scale==1.0", "--store", str(self.store.root)])
            self.assertEqual(0, status)
            self.assertIn("legacy.scale==1.0", output.getvalue())
            with self.assertRaises(ContractError):
                load_local_flow("unsafe")
            self.assertEqual([], list(external.iterdir()))

    def test_legacy_prose_is_bounded_only_in_the_advisory_interface(self):
        from weavem import Project
        from weavem.contracts import Manifest

        prose = "d" * 4097
        updated = json.loads(self.original) | {"description": prose, "inputs": [prose], "output": prose}
        original = Manifest.from_mapping(updated).to_json_bytes()
        self.pinned.write_bytes(original)
        digest = sha256(original).hexdigest()
        (self.root / "weavem.toml").write_text(
            '[tasks.scale]\nrelease="legacy.scale==1.0"\nsource="task-store"\n'
            f'manifest_sha256="{digest}"\n'
        )
        project = Project.open(self.root)
        report = project.inspect()
        self.assertTrue(report["complete"])
        release, = report["releases"]
        self.assertEqual(updated, release["metadata"])
        self.assertEqual(updated, project.metadata()["releases"][0]["metadata"])
        self.assertEqual(digest, release["manifest_sha256"])
        interface = release["interface"]
        self.assertFalse(interface["complete"])
        self.assertIn("legacy_text_truncated", interface["limitations"])
        self.assertEqual(prose[:4096], interface["description"])
        self.assertEqual([prose[:4096]], interface["legacy"]["inputs"])
        self.assertEqual(prose[:4096], interface["legacy"]["output"])
        self.assertEqual(original, self.pinned.read_bytes())
