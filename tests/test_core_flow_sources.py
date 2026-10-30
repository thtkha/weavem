"""One ordered, direct-only flow discovery contract for all consumers."""
from pathlib import Path
import unittest
from _support import workspace
from weavem.config import resolve_project
from weavem.contracts import ContractError
from weavem.flow_sources import flow_definitions, flow_directories, flow_metadata_path


class CoreFlowSourcesTests(unittest.TestCase):
    def test_configured_roots_replace_default_deduplicate_and_scan_directly(self):
        with workspace() as raw:
            root = Path(raw)
            (root / 'weavem.toml').write_text('[weavem]\nflow_paths=["pipelines", "./pipelines", "other"]\n')
            (root / 'pipelines' / 'nested').mkdir(parents=True)
            (root / 'other').mkdir()
            (root / 'flows').mkdir()
            for path in (root / 'pipelines' / 'first.toml', root / 'other' / 'second.toml', root / 'flows' / 'ignored.toml', root / 'pipelines' / 'nested' / 'ignored.toml'):
                path.write_text('')
            config = resolve_project(root)
            self.assertEqual((root / 'pipelines', root / 'other'), flow_directories(config))
            self.assertEqual({'first', 'second'}, set(flow_definitions(config)))
            self.assertEqual(root / 'other' / 'second.toml', flow_metadata_path(config, 'second'))
            self.assertEqual(root / 'pipelines' / 'new.toml', flow_metadata_path(config, 'new'))

    def test_default_absolute_roots_ambiguity_and_non_directory_rejection(self):
        with workspace() as raw:
            root = Path(raw); project = root / 'project'; project.mkdir()
            self.assertEqual((project / 'flows',), flow_directories(resolve_project(project)))
            external = root / 'shared'; external.mkdir()
            (project / 'weavem.toml').write_text(f'[weavem]\nflow_paths=["local", "{external}"]\n')
            (project / 'local').mkdir()
            for directory in (external, project / 'local'):
                (directory / 'same.toml').write_text('')
            with self.assertRaisesRegex(ContractError, 'ambiguous.*same'):
                flow_definitions(resolve_project(project))
            (project / 'local' / 'same.toml').unlink()
            (project / 'local').rmdir(); (project / 'local').write_text('not a directory')
            with self.assertRaisesRegex(ContractError, 'director'):
                flow_directories(resolve_project(project))

    def test_empty_or_symlinked_roots_are_rejected(self):
        with workspace() as raw:
            root = Path(raw)
            for value in ('[]', '[""]', '[1]', '"flows"'):
                (root / 'weavem.toml').write_text(f'[weavem]\nflow_paths={value}\n')
                with self.assertRaises(ContractError): resolve_project(root)
            (root / 'real').mkdir(); (root / 'linked').symlink_to(root / 'real', target_is_directory=True)
            (root / 'weavem.toml').write_text('[weavem]\nflow_paths=["linked"]\n')
            with self.assertRaisesRegex(ContractError, 'symlink'): resolve_project(root)

    def test_loader_resolves_custom_source_filename_without_importing_it(self):
        from weavem.flows import _spec
        with workspace() as raw:
            root = Path(raw)
            (root / 'weavem.toml').write_text('[weavem]\nflow_paths=["pipelines"]\n')
            (root / 'pipelines').mkdir()
            (root / 'pipelines' / 'delivery.toml').write_text('[flow]\nflow_id="demo.delivery"\nversion="1"\nsource="implementation.py"\nexport="deliver"\ntasks=[]\n')
            source = root / 'pipelines' / 'implementation.py'
            source.write_text('raise RuntimeError("must not execute")\n')
            spec, resolved = _spec(resolve_project(root), 'delivery')
            self.assertEqual('deliver', spec.export)
            self.assertEqual(source, resolved)
