"""Task artifact formats evolve without rewriting legacy pinned bytes."""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch

from _support import workspace
from weavem.build import build, publish
from weavem.contracts import IntegrityError, Manifest, ManifestError, SourceSpec
from weavem.interfaces import source_interface
from weavem.runtime import load_export


class ManifestV2Tests(unittest.TestCase):
    def _legacy(self):
        return Manifest(1, 'legacy.task', '1.0.0', 'python',
                        '_weavem_legacy_task_1234567890abcdef', 'run',
                        '_weavem_legacy_task_1234567890abcdef.py', '0' * 64, 12,
                        '1' * 64, 'cpython-312', 'linux-x86_64', None, (), None,
                        ('value',), 'Any', {'backend': 'python'})

    def test_schema_one_canonical_digest_is_unchanged(self):
        original = self._legacy().to_json_bytes()
        self.assertEqual('e1b7d6d2b2e40a0dc96849901516effbf18fbbff2994e5c3cd524eb74674d49a', sha256(original).hexdigest())
        self.assertNotIn('interface', json.loads(original))
        self.assertEqual(original, Manifest.from_json_bytes(original).to_json_bytes())
        self.assertEqual(1, SourceSpec(1, 'local.task', '1', 'python', 'implementation.py', 'run').schema)

    def test_schema_two_embeds_a_validated_interface(self):
        description = source_interface('def run(value: int = 1) -> int: return value')
        manifest = replace(self._legacy(), schema=2, interface=description)
        encoded = manifest.to_json_bytes()
        self.assertEqual(description, json.loads(encoded)['interface'])
        self.assertEqual(encoded, Manifest.from_json_bytes(encoded).to_json_bytes())
        with self.assertRaises(TypeError):
            manifest.interface['complete'] = False
        for changed in (description | {'schema': 20}, description | {'extra': True}):
            with self.subTest(changed=changed), self.assertRaises(ManifestError):
                replace(manifest, interface=changed)
        with self.assertRaises(ManifestError):
            replace(self._legacy(), schema=2)
        with self.assertRaises(ManifestError):
            replace(self._legacy(), interface=description)
        with self.assertRaises(ManifestError):
            Manifest.from_mapping(self._legacy().to_mapping() | {'interface': None})
        with self.assertRaises(ManifestError):
            replace(self._legacy(), schema=3)

    def _author(self, root: Path, backend: str) -> Path:
        root.mkdir()
        (root / 'task.toml').write_text(f'[task]\ntask_id="interfaces.example.{backend}"\nversion="1.0.0"\n'
                                       f'backend="{backend}"\nsource="implementation.py"\nexport="run"\n')
        (root / 'implementation.py').write_text('def run(value: int, offset: int = 2) -> int:\n    """Add an offset."""\n    return value + offset\n')
        (root / 'tests').mkdir()
        (root / 'tests/test_task.py').write_text('import unittest\nfrom implementation import run\nclass Behavior(unittest.TestCase):\n    def test_run(self): self.assertEqual(42, run(40))\n')
        return root

    def test_python_and_native_builds_retain_source_interface_after_publish(self):
        for backend in ('python', 'cython'):
            with self.subTest(backend=backend), workspace('interface-release-') as temporary:
                root = Path(temporary)
                author = self._author(root / 'author', backend)
                expected = source_interface((author / 'implementation.py').read_bytes())
                candidate = build(author, work_dir=root / 'work')
                original = candidate.manifest_path.read_bytes()
                self.assertEqual(2, json.loads(original)['schema'])
                self.assertEqual(expected, json.loads(original)['interface'])
                release = publish(candidate, store=root / 'store')
                self.assertEqual(original, release.manifest_path.read_bytes())
                self.assertEqual({'manifest.json', json.loads(original)['artifact_name']}, {path.name for path in release.root.iterdir()})
                shutil.rmtree(author)
                self.assertEqual(expected, Manifest.from_json_bytes(release.manifest_path.read_bytes()).to_mapping()['interface'])
                self.assertEqual(42, load_export(release)(40))

    def test_interface_uses_the_build_snapshot_not_later_author_edits(self):
        from weavem.build import _build_python

        with workspace('interface-snapshot-') as temporary:
            root = Path(temporary)
            author = self._author(root / 'author', 'python')
            original = source_interface((author / 'implementation.py').read_bytes())

            def edit_author(snapshot, staging, leaf):
                (author / 'implementation.py').write_text('def run(replacement: str = "changed"): return replacement\n')
                return _build_python(snapshot, staging, leaf)

            with patch('weavem.build._build_python', side_effect=edit_author):
                candidate = build(author, work_dir=root / 'work')
            self.assertEqual(original, Manifest.from_json_bytes(candidate.manifest_path.read_bytes()).to_mapping()['interface'])

    def test_advisory_limits_never_prevent_valid_python_from_running(self):
        from weavem import Project, task

        examples = {
            "expression": ("run", "x=" + "+".join(["1"] * 550) + "\ndef run(value): return value + 1\n"),
            "nested": ("run", "def run(value, x=" + "[" * 30 + "0" + "]" * 30 + "): return value + 1\n"),
            "dynamic": ("class", 'globals()["class"] = lambda value: value + 1\n'),
            "integer": ("run", "def run(value, x=0x" + "F" * 3700 + "): return value + 1\n"),
        }
        for name, (export, source) in examples.items():
            with self.subTest(name=name), workspace("advisory-") as raw:
                root = Path(raw)
                author = root / "tasks" / name
                (author / "tests").mkdir(parents=True)
                (root / "weavem.toml").write_text(f'[tasks.example]\npath="tasks/{name}"\n')
                (author / "task.toml").write_text(
                    f'[task]\ntask_id="advisory.{name}"\nversion="1"\nexport="{export}"\n'
                )
                (author / "implementation.py").write_text(source)
                (author / "tests/test_task.py").write_text(
                    "import unittest, implementation\nclass T(unittest.TestCase):\n"
                    f"    def test_export(self): self.assertEqual(8, getattr(implementation, {export!r})(7))\n"
                )
                self.assertEqual(8, task("example", project=root).fn(7))
                report = Project.open(root).inspect()
                self.assertTrue(report["complete"])
                interface = report["tasks"][0]["interface"]
                self.assertFalse(interface["complete"])
                self.assertTrue(interface["limitations"])
                candidate = build(author, project=root, work_dir=root / "work")
                manifest = json.loads(candidate.manifest_path.read_bytes())
                self.assertEqual(2, manifest["schema"])
                self.assertEqual(interface, manifest["interface"])
                self.assertEqual(8, load_export(candidate)(7))
                with self.assertRaises(ManifestError):
                    Manifest.from_mapping(manifest | {"interface": interface | {"extra": True}})

    def test_schema_one_flow_pins_mixed_task_schemas_and_interface_tampering_fails(self):
        from test_store_runtime import stage
        from weavem.bindings import manifest_digest
        from weavem.flow_contracts import FlowManifest
        from weavem.flows import build_flow, load_flow, publish_flow
        from weavem.store import LocalStore

        with workspace('mixed-task-schemas-') as temporary:
            root = Path(temporary)
            store = LocalStore(root / 'task-store')
            old = store.publish(stage(root / 'legacy', task_id='interfaces.legacy'))
            modern = publish(build(self._author(root / 'modern', 'python'), work_dir=root / 'work'), store=store)
            self.assertEqual([1, 2], [Manifest.from_json_bytes(ref.manifest_path.read_bytes()).schema for ref in (old, modern)])
            config = '[weavem]\nstore="task-store"\nwork_dir="work"\n'
            for alias, ref in [('old', old), ('modern', modern)]:
                manifest = Manifest.from_json_bytes(ref.manifest_path.read_bytes())
                config += (f'\n[tasks.{alias}]\nrelease="{manifest.task_id}=={manifest.version}"\n'
                           f'source="task-store"\nmanifest_sha256="{manifest_digest(ref.manifest_path)}"\n')
            (root / 'weavem.toml').write_text(config)
            (root / 'flows').mkdir()
            (root / 'flows/mixed.toml').write_text('[flow]\nschema=1\nflow_id="interfaces.mixed"\nversion="1"\nsource="mixed.py"\nexport="mixed"\ntasks=["old","modern"]\n')
            (root / 'flows/mixed.py').write_text('from weavem import flow, task\nold=task("old")\nmodern=task("modern")\n@flow\ndef mixed(value): return modern.fn(old.fn(value))\n')
            tests = root / 'tests/flows/mixed'
            tests.mkdir(parents=True)
            (tests / 'test_source.py').write_text('import unittest\nfrom flows.mixed import mixed\nclass Import(unittest.TestCase):\n    def test_import(self): self.assertTrue(callable(mixed))\n')
            candidate = build_flow('mixed', project=root)
            release = publish_flow(candidate, store=store)
            self.assertEqual(1, FlowManifest.from_json_bytes(release.manifest_path.read_bytes()).schema)
            fn = load_flow('interfaces.mixed', '1', store=store).fn
            self.assertEqual(42, fn(20))
            metadata = json.loads(modern.manifest_path.read_bytes())
            metadata['interface']['description'] = 'Changed after publication'
            modern.manifest_path.write_text(json.dumps(metadata))
            with self.assertRaisesRegex(IntegrityError, 'pinned flow dependency differs'):
                fn(20)


if __name__ == '__main__':
    unittest.main()
