"""Resilient, data-only inspection shares strict metadata validation."""
from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import patch
import subprocess
import sys
import unittest

from _support import workspace
import test_project_metadata as fixtures
from weavem import Project
from weavem.contracts import ContractError


class CoreInspectionTests(unittest.TestCase):
    _project = fixtures.ProjectMetadataTests._project
    _task = fixtures.ProjectMetadataTests._task
    _flow = fixtures.ProjectMetadataTests._flow
    _append_local_binding = fixtures.ProjectMetadataTests._append_local_binding
    _append_release_binding = fixtures.ProjectMetadataTests._append_release_binding

    def test_broken_definitions_and_bindings_do_not_hide_healthy_items(self):
        with workspace() as raw:
            root = self._project(Path(raw) / 'project')
            self._task(root / 'tasks' / 'good', 'demo.good')
            self._append_local_binding(root, 'good', 'tasks/good')
            self._flow(root, 'good_flow', ['good'])
            bad = root / 'tasks' / 'broken'; bad.mkdir()
            (bad / 'task.toml').write_text('[task\nbroken =')
            self._flow(root, 'missing_alias', ['absent'])
            with (root / 'weavem.toml').open('a') as stream:
                stream.write('\n[tasks.bad]\nrelease = "not-a-pin"\n')
            report = Project.open(root).inspect()
            self.assertFalse(report['complete'])
            self.assertEqual(1, report['schema'])
            self.assertEqual(['demo.good'], [item['metadata']['task_id'] for item in report['tasks'] if item['valid']])
            self.assertEqual(['good_flow'], [Path(item['path']).stem for item in report['flows'] if item['valid']])
            self.assertEqual(['bad'], [item['alias'] for item in report['bindings'] if not item['valid']])
            self.assertTrue(any(item['path'].endswith('broken/task.toml') and not item['valid'] for item in report['tasks']))
            self.assertTrue({'task.invalid', 'flow.invalid', 'binding.invalid'} <= {item['code'] for item in report['diagnostics']})
            for diagnostic in report['diagnostics']:
                self.assertTrue(diagnostic['location'])
                self.assertEqual('error', diagnostic['severity'])
                self.assertTrue(diagnostic['message'])
            json.dumps(report, allow_nan=False)
            with self.assertRaises(ContractError):
                Project.open(root).metadata()

    def test_clean_inspection_projects_to_the_unchanged_strict_metadata_shape(self):
        with workspace() as raw:
            root = self._project(Path(raw) / 'project')
            self._task(root / 'tasks' / 'good', 'demo.good')
            self._append_local_binding(root, 'good', 'tasks/good')
            self._flow(root, 'pipeline', ['good'])
            project = Project.open(root)
            report, metadata = project.inspect(), project.metadata()
            self.assertTrue(report['complete'])
            self.assertEqual([], report['diagnostics'])
            self.assertEqual({'schema', 'project', 'tasks', 'flows', 'bindings', 'releases'}, set(metadata))
            self.assertEqual(metadata['tasks'], [{'path': item['path'], 'metadata': item['metadata']} for item in report['tasks']])
            self.assertEqual(metadata['flows'], [{'path': item['path'], 'metadata': item['metadata']} for item in report['flows']])

    def test_ambiguous_flows_are_each_invalid_without_hiding_other_definitions(self):
        with workspace() as raw:
            root = self._project(Path(raw) / 'project')
            (root / 'weavem.toml').write_text('[weavem]\nflow_paths = ["first", "second"]\n')
            for name in ('first', 'second'):
                directory = root / name; directory.mkdir()
                (directory / 'duplicate.toml').write_text('[flow]\nflow_id="demo.duplicate"\nversion="1"\nsource="duplicate.py"\nexport="run"\ntasks=[]\n')
                (directory / 'duplicate.py').write_text('def run(): return 1\n')
            report = Project.open(root).inspect()
            self.assertEqual(2, len(report['flows']))
            self.assertTrue(all(not item['valid'] for item in report['flows']))
            self.assertEqual({'flow.ambiguous'}, {item['code'] for item in report['diagnostics']})
            with self.assertRaisesRegex(ContractError, 'ambiguous'):
                Project.open(root).metadata()

    def test_unsafe_binding_is_diagnostic_but_untrustworthy_roots_are_fatal(self):
        with workspace() as raw:
            root = self._project(Path(raw) / 'project')
            self._task(root / 'tasks' / 'good', 'demo.good')
            with (root / 'weavem.toml').open('a') as stream:
                stream.write('\n[tasks.unsafe]\npath="../outside"\n')
            report = Project.open(root).inspect()
            self.assertFalse(report['bindings'][0]['valid'])
            self.assertTrue(report['tasks'][0]['valid'])
            (root / 'weavem.toml').write_text('[weavem]\nflow_paths=[]\n')
            with self.assertRaisesRegex(ContractError, 'flow_paths'):
                Project.open(root).inspect()

    def test_inspection_does_not_execute_code_import_prefect_or_write(self):
        with workspace() as raw:
            root = self._project(Path(raw) / 'project')
            self._task(root / 'tasks' / 'good', 'demo.good', marker=root / 'executed')
            self._flow(root, 'pipeline', [], marker=root / 'flow-executed')
            before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            code = 'import sys; from weavem import Project; assert "prefect" not in sys.modules; r=Project.open(sys.argv[1]).inspect(); assert r["complete"]; assert "prefect" not in sys.modules'
            environment = os.environ | {'PYTHONPATH': str(Path(__file__).resolve().parents[1] / 'src')}
            result = subprocess.run([sys.executable, '-B', '-c', code, str(root)], cwd=root, env=environment, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stderr)
            after = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            self.assertEqual(before, after)

    def test_symlinked_bound_task_does_not_hide_healthy_task(self):
        with workspace() as raw:
            root = self._project(Path(raw) / 'project')
            self._task(root / 'tasks' / 'good', 'demo.good')
            real = self._task(root / 'real', 'demo.real')
            (root / 'linked').symlink_to(real, target_is_directory=True)
            self._append_local_binding(root, 'linked', 'linked')
            report = Project.open(root).inspect()
            self.assertFalse(report['complete'])
            self.assertTrue(any(item['valid'] and item['metadata']['task_id'] == 'demo.good' for item in report['tasks']))
            self.assertTrue(any('symlink' in item['message'] for item in report['diagnostics']))
            with self.assertRaisesRegex(ContractError, 'symlink'):
                Project.open(root).metadata()

    def test_unresolved_release_invalidates_its_flow_without_hiding_local_definitions(self):
        with workspace() as raw:
            root = self._project(Path(raw) / 'project')
            self._task(root / 'tasks' / 'good', 'demo.good')
            self._append_local_binding(root, 'good', 'tasks/good')
            self._flow(root, 'healthy', ['good'])
            self._flow(root, 'missing_release', ['released'])
            with (root / 'weavem.toml').open('a') as stream:
                stream.write('\n[tasks.released]\nrelease="demo.absent==1"\nsource="task-store"\nmanifest_sha256="' + '0' * 64 + '"\n')
            report = Project.open(root).inspect()
            flows = {Path(item['path']).stem: item for item in report['flows']}
            self.assertTrue(flows['healthy']['valid'])
            self.assertFalse(flows['missing_release']['valid'])
            self.assertFalse(next(item for item in report['bindings'] if item['alias'] == 'released')['valid'])
            self.assertTrue(any(item['code'] == 'binding.release' for item in report['diagnostics']))

    def test_unreadable_discovery_root_reports_incomplete_inventory(self):
        with workspace() as raw:
            root = self._project(Path(raw) / 'project')
            self._task(root / 'tasks' / 'good', 'demo.good')
            self._flow(root, 'pipeline', [])
            original = Path.iterdir
            def unreadable(path):
                if path == root / 'flows':
                    raise PermissionError('flow directory denied')
                return original(path)
            with patch.object(Path, 'iterdir', unreadable):
                report = Project.open(root).inspect()
                self.assertFalse(report['complete'])
                self.assertTrue(report['tasks'][0]['valid'])
                self.assertEqual('flow.discovery', report['diagnostics'][0]['code'])
                with self.assertRaisesRegex(ContractError, 'denied'):
                    Project.open(root).metadata()

    def test_source_interfaces_are_inspectable_without_changing_strict_metadata(self):
        with workspace() as raw:
            root = self._project(Path(raw) / 'project')
            directory = self._task(root / 'tasks' / 'good', 'demo.good')
            (directory / 'implementation.py').write_text('def run(text: str, limit: int = 100) -> str:\n    """Summarize text."""\n    return text[:limit]\n')
            project = Project.open(root)
            interface = project.inspect()['tasks'][0]['interface']
            self.assertEqual('source', interface['origin'])
            self.assertTrue(interface['complete'])
            self.assertEqual(['text', 'limit'], [item['name'] for item in interface['parameters']])
            self.assertEqual(100, interface['parameters'][1]['default'])
            self.assertNotIn('interface', project.metadata()['tasks'][0])

    def test_published_interfaces_and_legacy_descriptions_are_json_compatible(self):
        from dataclasses import replace
        from test_store_runtime import stage
        from weavem.contracts import Manifest
        from weavem.interfaces import source_interface
        from weavem.store import LocalStore
        with workspace() as raw:
            root = self._project(Path(raw) / 'project')
            store = LocalStore(root / 'task-store')
            legacy = store.publish(stage(root / 'legacy', task_id='demo.legacy'))
            self._append_release_binding(root, 'legacy', legacy)
            candidate = stage(root / 'modern', task_id='demo.modern')
            manifest = Manifest.from_json_bytes((candidate / 'manifest.json').read_bytes())
            description = source_interface('def run(value: int = 4) -> int: return value')
            modern = replace(manifest, schema=2, interface=description)
            (candidate / 'manifest.json').write_bytes(modern.to_json_bytes())
            released = store.publish(candidate)
            self._append_release_binding(root, 'modern', released)
            project = Project.open(root)
            report = project.inspect()
            self.assertTrue(report['complete'])
            by_id = {item['metadata']['task_id']: item for item in report['releases']}
            self.assertEqual('legacy', by_id['demo.legacy']['interface']['origin'])
            self.assertFalse(by_id['demo.legacy']['interface']['complete'])
            self.assertEqual(description, by_id['demo.modern']['interface'])
            json.dumps(report, allow_nan=False)
            self.assertTrue(all('interface' not in item for item in project.metadata()['releases']))

    def test_binding_path_spellings_deduplicate_without_tainting_symlink_aliases(self):
        with workspace() as raw:
            root = self._project(Path(raw) / 'project')
            task = self._task(root / 'tasks' / 'good', 'demo.good')
            (root / 'tasks' / 'nested').mkdir()
            self._append_local_binding(root, 'good', 'tasks/nested/../good')
            project = Project.open(root)
            self.assertEqual(1, len(project.inspect()['tasks']))
            self.assertEqual(1, len(project.metadata()['tasks']))
            (root / 'linked').symlink_to(task, target_is_directory=True)
            self._append_local_binding(root, 'linked', 'linked')
            report = project.inspect()
            bindings = {item['alias']: item for item in report['bindings']}
            self.assertTrue(bindings['good']['valid'])
            self.assertFalse(bindings['linked']['valid'])
