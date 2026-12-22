"""Execution snapshots can be pinned without importing changed user code."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from _support import workspace
from weavem.flows import FlowError, load_local_flow


class FlowRevisionGuardTests(unittest.TestCase):
    def test_build_recovers_source_metadata_and_pinned_task_before_testing(self):
        self._assert_recovered_build("sample")

    def test_build_through_sibling_recovers_shared_source_before_testing(self):
        self._assert_recovered_build("other")

    def _assert_recovered_build(self, name):
        from weavem import authoring
        from weavem.bindings import manifest_digest
        from weavem.build import build, publish
        from weavem.flows import build_flow, load_flow, publish_flow
        from weavem.store import LocalStore

        with workspace("recovered-build-") as directory:
            root = Path(directory)
            store = LocalStore(root / "task-store")
            task = root / "identity"
            (task / "tests").mkdir(parents=True)
            (task / "task.toml").write_text('[task]\ntask_id="revision.identity"\nversion="1"\n')
            (task / "implementation.py").write_text('def run(value):\n    """Original identity."""\n    return value\n')
            (task / "tests/test_task.py").write_text(
                "import unittest, implementation\nclass T(unittest.TestCase):\n"
                "    def test_identity(self): self.assertEqual(1, implementation.run(1))\n"
            )
            ref = publish(build(task, work_dir=root / "work"), store=store)
            digest = manifest_digest(ref.manifest_path)
            (root / "weavem.toml").write_text(
                '[tasks.identity]\nrelease="revision.identity==1"\nsource="task-store"\n'
                f'manifest_sha256="{digest}"\n'
            )
            source = ('from weavem import flow, task\nidentity = task("identity")\n'
                      '@flow\ndef sample():\n    """Original flow."""\n    return identity.fn(1)\n')
            metadata = ('[flow]\nflow_id="revision.sample"\nversion="1"\n'
                        'source="sample.py"\nexport="sample"\ntasks=["identity"]\n')
            saved = authoring.write_flow("sample", source, metadata, None, root)
            sibling = saved.metadata_path.with_name("other.toml")
            sibling.write_text(metadata.replace("revision.sample", "revision.other"))
            before = authoring.read_flow("other", root)
            tests = root / "tests/flows" / name
            tests.mkdir(parents=True)
            (tests / "test_flow.py").write_text(
                "import unittest\nfrom flows.sample import sample\nclass T(unittest.TestCase):\n"
                "    def test_callable(self): self.assertTrue(callable(sample))\n"
            )
            replace = authoring.os.replace

            def interrupt(staged, destination):
                if destination == saved.metadata_path:
                    raise OSError("interrupted metadata replacement")
                return replace(staged, destination)

            edited = source.replace("Original flow", "Edited flow").replace("identity.fn(1)", "identity.fn(2)")
            with patch.object(authoring.os, "replace", side_effect=interrupt), patch.object(
                    authoring, "_recover_journal", side_effect=[None, OSError("interrupted recovery")]):
                with self.assertRaisesRegex(authoring.AuthoringError, "journal retained"):
                    authoring.write_flow("sample", edited, metadata.replace('version="1"', 'version="2"'),
                                         saved.revision, root)
            self.assertEqual(edited, saved.source_path.read_text())
            self.assertEqual(metadata, saved.metadata_path.read_text())
            candidate = build_flow(name, project=root, work_dir=root / "work")
            self.assertEqual(source, saved.source_path.read_text())
            self.assertFalse(list(saved.metadata_path.parent.glob("*.journal")))
            self.assertEqual(saved, authoring.read_flow("sample", root))
            self.assertEqual(before, authoring.read_flow("other", root))
            manifest = json.loads(candidate.manifest_path.read_bytes())
            self.assertEqual(f"revision.{name}", manifest["flow_id"])
            self.assertEqual("1", manifest["version"])
            self.assertEqual(source.encode(), (candidate.root / manifest["artifact_name"]).read_bytes())
            self.assertEqual([{"alias": "identity", "task_id": "revision.identity", "version": "1",
                               "manifest_sha256": digest}], manifest["task_dependencies"])
            pinned = json.loads(store.resolve("revision.identity", "1").manifest_path.read_bytes())
            self.assertEqual("Original identity.", pinned["interface"]["description"])
            publish_flow(candidate, store=store)
            released = load_flow(f"revision.{name}", "1", store=store)
            self.assertEqual(1, released.fn())
            self.assertEqual(1, load_local_flow("sample", project=root).fn())
            self.assertEqual(1, load_local_flow("other", project=root).fn())
            authoring.write_flow("other", edited, before.metadata.replace('version="1"', 'version="2"'),
                                 before.revision, root)
            self.assertEqual(2, load_local_flow("sample", project=root).fn())
            self.assertEqual(2, load_local_flow("other", project=root).fn())
            self.assertEqual(1, released.fn())

    def test_expected_hashes_pin_the_source_and_metadata_bytes_used(self):
        with workspace() as directory:
            root = Path(directory)
            (root / 'weavem.toml').write_text('[weavem]\nflow_paths=["pipelines"]\n')
            (root / 'pipelines').mkdir()
            metadata = root / 'pipelines' / 'example.toml'
            source = root / 'pipelines' / 'implementation.py'
            metadata.write_text('[flow]\nflow_id="revision.example"\nversion="1.0.0"\n'
                                'source="implementation.py"\nexport="example"\ntasks=[]\n')
            source.write_text('from weavem import flow\n@flow\ndef example(): return 7\n')
            pins = {'expected_source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                    'expected_metadata_sha256': hashlib.sha256(metadata.read_bytes()).hexdigest()}
            self.assertEqual(7, load_local_flow('example', project=root, **pins).fn())
            source.write_text('raise RuntimeError("changed source must not be imported")\n')
            with self.assertRaisesRegex(FlowError, 'source changed'):
                load_local_flow('example', project=root, **pins)
            metadata.write_text(metadata.read_text().replace('1.0.0', '1.0.1'))
            with self.assertRaisesRegex(FlowError, 'metadata changed'):
                load_local_flow('example', project=root, **pins)


if __name__ == '__main__':
    unittest.main()
