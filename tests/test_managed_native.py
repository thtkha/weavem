"""Managed authoring: no host compiler/headers, and behavioral tests on native bytes."""
from pathlib import Path
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

from _support import workspace
from weavem.build import BuildError, build
from weavem.contracts import CompatibilityError, require_supported_runtime
from weavem.native import NativeError, _headers, _prepare, check_native


class ManagedNativeTests(unittest.TestCase):
    def test_managed_compiler_rejects_nonpinned_versions_before_probe(self):
        for version in ('0.17.0', '0.17.1'):
            with self.subTest(version=version), \
                    patch('weavem.native.require_supported_runtime'), \
                    patch('weavem.native.importlib.metadata.version', return_value=version), \
                    patch('weavem.native._headers') as headers:
                with self.assertRaisesRegex(NativeError, r'Expected managed ziglang 0\.17\.0\.post0'):
                    _prepare(Path('unused'))
                headers.assert_not_called()

    def test_managed_compiler_accepts_exact_post_release_and_records_provenance(self):
        with patch('weavem.native.require_supported_runtime'), \
                patch('weavem.native.importlib.metadata.version', return_value='0.17.0.post0') as version, \
                patch('weavem.native._headers', return_value=([], 'test-headers')), \
                patch.object(Path, 'write_text'), \
                patch('weavem.native._run') as run:
            _, _, facts = _prepare(Path('unused'))
        version.assert_called_once_with('ziglang')
        self.assertEqual(facts['compiler'], 'ziglang==0.17.0.post0')
        self.assertEqual(run.call_count, 2)

    def test_supported_runtime_version_boundaries(self):
        from types import SimpleNamespace

        for version in ((3, 12), (3, 13), (3, 14), (3, 15), (3, 11), (3, 16)):
            with self.subTest(version=version), \
                    patch('weavem.contracts.sys.version_info', version), \
                    patch('weavem.contracts.sys.implementation', SimpleNamespace(name='cpython')), \
                    patch('weavem.contracts.sys.platform', 'linux'), \
                    patch('weavem.contracts._platform.machine', return_value='x86_64'), \
                    patch('weavem.contracts._platform.libc_ver', return_value=('glibc', '2.28')), \
                    patch('weavem.contracts.sysconfig.get_config_var', return_value=0):
                if (3, 12) <= version <= (3, 15):
                    require_supported_runtime()
                else:
                    with self.assertRaises(CompatibilityError):
                        require_supported_runtime()

        with patch('weavem.contracts.sys.implementation', SimpleNamespace(name='pypy')), \
                patch('weavem.contracts.sys.version_info', (3, 15)):
            with self.assertRaises(CompatibilityError):
                require_supported_runtime()

    def author(self, root, *, source='def run(value): return value * 2\n', body='self.assertEqual(run(3), 6)'):
        task = root / 'task'; task.mkdir()
        (task / 'task.toml').write_text('[task]\ntask_id="managed.example"\nversion="1.0.0"\nbackend="cython"\nsource="implementation.py"\nexport="run"\n')
        (task / 'implementation.py').write_text(source)
        (task / 'tests').mkdir()
        (task / 'tests/test_task.py').write_text('import unittest\nimport implementation\nfrom implementation import run\n\nclass Tests(unittest.TestCase):\n    def test_behavior(self):\n        '+body+'\n')
        return task

    def test_managed_build_needs_no_configured_compiler_or_headers_and_is_reproducible_here(self):
        with workspace() as temporary, patch.dict(os.environ, {
            'CC': '/unavailable/compiler', 'CXX': '/unavailable/compiler',
            'CPATH': '/unavailable/headers', 'CFLAGS': '-this-would-fail',
        }):
            root = Path(temporary)
            task = self.author(root)
            first = build(task, work_dir=root/'work')
            second = build(task, work_dir=root/'work')
            a = json.loads(first.manifest_path.read_text())
            b = json.loads(second.manifest_path.read_text())
            self.assertEqual(a, b)
            payload = first.root / a['artifact_name']
            self.assertEqual(payload.read_bytes()[:4], b'\x7fELF')
            self.assertNotIn(str(root).encode(), payload.read_bytes())
            self.assertEqual(a['build']['compiler'], 'ziglang==0.17.0.post0')
            self.assertEqual(set(p.name for p in first.root.iterdir()), {'manifest.json', payload.name})

    def test_source_pass_native_behavior_fail_does_not_create_candidate(self):
        with workspace() as temporary:
            root = Path(temporary)
            task = self.author(root, source='import cython\ndef run(): return cython.compiled\n', body='self.assertFalse(run())')
            with self.assertRaisesRegex(BuildError, 'compiled artifact tests failed'):
                build(task, work_dir=root/'work')
            self.assertEqual(list((root/'work').iterdir()), [])

    def test_compiled_suite_cannot_fall_back_to_source(self):
        with workspace() as temporary:
            root = Path(temporary)
            body = "self.assertIn(implementation.__file__.rsplit('.',1)[-1], ('py','so'))\n        if implementation.__file__.endswith('.so'):\n            import sys, importlib\n            del sys.modules['implementation']\n            with self.assertRaises(ModuleNotFoundError): importlib.import_module('implementation')"
            build(self.author(root, body=body), work_dir=root/'work')

    def test_compiled_suite_cannot_mutate_published_bytes(self):
        with workspace() as temporary:
            root = Path(temporary)
            body = "self.assertEqual(run(3),6)\n        if implementation.__file__.endswith('.so'):\n            from pathlib import Path\n            Path(implementation.__file__).write_bytes(b'not an extension')"
            with self.assertRaisesRegex(BuildError, 'mutated|compiled artifact tests failed'):
                build(self.author(root, body=body), work_dir=root/'work')
            self.assertEqual(list((root/'work').iterdir()), [])

    def test_missing_unmatched_headers_fail_without_os_install(self):
        with workspace() as temporary:
            with patch('weavem.native.sysconfig.get_config_vars', return_value={'SOABI': 'not-supported'}), patch('weavem.native.sysconfig.get_path', return_value='/missing'), patch('weavem.native.sysconfig.get_config_h_filename', return_value='/missing/pyconfig.h'):
                with self.assertRaisesRegex(NativeError, 'not supported'):
                    _headers(Path(temporary))

    def test_doctor_checks_available_headers(self):
        with workspace() as temporary:
            result = check_native(Path(temporary))
            self.assertTrue(result['headers'] == 'interpreter'
                            or result['headers'].startswith('cpython-'))
            self.assertEqual(list(Path(temporary).iterdir()), [])

    def test_matching_bundle_is_verified_and_extracted(self):
        import weavem.native as native
        resources = Path(native.__file__).with_name('_native_headers')
        for path in sorted(resources.glob('*.json')):
            record = json.loads(path.read_text())
            with self.subTest(bundle=path.name), workspace() as temporary:
                config = record['config'] | {'SOABI': record['soabi']}
                with patch('weavem.native.sys.version_info', tuple(record['version'])), \
                        patch('weavem.native.sysconfig.get_config_vars', return_value=config):
                    paths, identity = _headers(Path(temporary))
                self.assertEqual(identity, path.stem)
                self.assertTrue((paths[0] / 'Python.h').is_file())
                self.assertTrue((paths[0] / 'pyconfig.h').is_file())

    def test_complete_interpreter_headers_are_used_when_no_bundle_matches(self):
        with workspace() as temporary:
            root = Path(temporary)
            (root / 'Python.h').write_text('/* interpreter header fixture */')
            config = root / 'pyconfig.h'; config.write_text('/* generated fixture */')
            with patch('weavem.native.sysconfig.get_config_vars', return_value={'SOABI': 'another-standard-distribution'}), patch('weavem.native.sysconfig.get_path', return_value=str(root)), patch('weavem.native.sysconfig.get_config_h_filename', return_value=str(config)):
                paths, identity = _headers(root)
            self.assertEqual(paths, [root])
            self.assertEqual(identity, 'interpreter')

    def test_nonstandard_runtime_builds_are_rejected(self):
        for flag in ('Py_DEBUG', 'Py_GIL_DISABLED', 'Py_TRACE_REFS'):
            with self.subTest(flag=flag), patch(
                    'weavem.contracts.sysconfig.get_config_var',
                    side_effect=lambda key: int(key == flag)):
                with self.assertRaisesRegex(CompatibilityError, 'GIL'):
                    require_supported_runtime()
