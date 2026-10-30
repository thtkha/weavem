"""Editor adapters consume the headless contracts rather than owning semantics."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch

from _support import workspace
from weavem.authoring import read_flow
from weavem.build import build, publish
from weavem.editor_flows import FlowPersistenceError, open_flow, save_flow
from weavem.editor_graph import editor_catalog
from weavem.project import Project
from tests import test_editor_flows as fixtures


class EditorCoreContractTests(unittest.TestCase):
    def test_public_inspection_keeps_healthy_catalog_and_item_diagnostics(self):
        with workspace('editor-inspection-') as temporary:
            root = fixtures.EditorFlowsTests().project(Path(temporary) / 'project')
            broken = root / 'tasks/broken'
            broken.mkdir()
            (broken / 'task.toml').write_text('[not valid TOML')
            (root / 'flows').mkdir()
            (root / 'flows/broken.toml').write_text('[not valid TOML')
            with patch.object(Project, '_metadata', side_effect=AssertionError('private metadata API used')):
                catalog = editor_catalog(root)
            self.assertFalse(catalog['complete'])
            self.assertEqual(2, len(catalog['bindings']))
            self.assertEqual(2, len(catalog['metadata']['tasks']))
            self.assertTrue(any(item['code'] == 'task.invalid' for item in catalog['diagnostics']))
            self.assertTrue(any(item['code'] == 'flow.invalid' for item in catalog['diagnostics']))

    def test_native_release_supplies_forms_and_parameter_names_without_source(self):
        with workspace('editor-native-interface-') as temporary:
            root = Path(temporary)
            author = root / 'author'
            author.mkdir()
            (author / 'task.toml').write_text('[task]\ntask_id="editor.interfaces.native"\nversion="1"\nbackend="cython"\n')
            (author / 'implementation.py').write_text('def run(text: str, count: int = 2) -> str:\n    """Repeat text."""\n    return text * count\n')
            (author / 'tests').mkdir()
            (author / 'tests/test_task.py').write_text('import unittest\nfrom implementation import run\nclass Test(unittest.TestCase):\n    def test_run(self): self.assertEqual("aa", run("a"))\n')
            (root / 'weavem.toml').write_text('[weavem]\nstore="task-store"\n')
            release = publish(build(author, project=root), project=root)
            from weavem.bindings import manifest_digest
            with (root / 'weavem.toml').open('a') as config:
                config.write('[tasks.repeat]\nrelease="editor.interfaces.native==1"\nsource="task-store"\n'
                             f'manifest_sha256="{manifest_digest(release.manifest_path)}"\n')
            shutil.rmtree(author)
            with patch('weavem.interfaces.source_interface', side_effect=AssertionError('published payload inspected as source')):
                catalog = editor_catalog(root)
            key = next(iter(catalog['bindings']))
            self.assertEqual('repeat', catalog['bindings'][key])
            hints = catalog['parameterHints'][key]
            self.assertEqual(['text', 'count'], [item['name'] for item in hints['parameters']])
            self.assertEqual(2, hints['parameters'][1]['defaultValue'])
            self.assertTrue(catalog['metadata']['releases'][0]['metadata']['interface']['complete'])

    def test_core_emits_statements_and_unchanged_save_preserves_handwritten_bytes(self):
        from weavem.composition import emit_flow
        # Patching the adapter's imported callable verifies generation delegates;
        # reference parity tests separately exercise the actual saved runtime.
        with workspace('editor-source-truth-') as temporary:
            helper = fixtures.EditorFlowsTests()
            root = helper.project(Path(temporary) / 'project')
            with patch('weavem.editor_flows.emit_flow', wraps=emit_flow) as emitter:
                saved = save_flow('demo', helper.graph(root), None, None, root)
            emitter.assert_called_once()
            self.assertIn('# weavem-step:', saved['source'])
            source = root / 'flows/demo.py'
            authored = '# Kept by the human author\n' + saved['source'].replace('_weavem_step_1', 'document')
            source.write_text(authored)
            opened = open_flow('demo', root)
            self.assertTrue(opened['editable'])
            save_flow('demo', opened['graph'], {'schema': 1, 'nodes': []}, opened['revision'], root)
            self.assertEqual(authored, source.read_text())
            document = read_flow('demo', root, companion_names=('demo.layout.json',))
            self.assertEqual(authored, document.source)
            self.assertEqual({'schema': 1, 'nodes': []}, json.loads(document.companions['demo.layout.json']))
            # Legacy ID markers remain readable; no executable meaning lives in
            # either spelling of the comments.
            source.write_text(authored.replace('# weavem-step:', '# weavem-node:'))
            self.assertEqual(opened['graph'], open_flow('demo', root)['graph'])

    def test_legacy_pending_editor_transaction_fails_closed_without_touching_files(self):
        with workspace('editor-old-journal-') as temporary:
            helper = fixtures.EditorFlowsTests()
            root = helper.project(Path(temporary) / 'project')
            saved = save_flow('demo', helper.graph(root), None, None, root)
            journal = root / 'flows/.weavem-editor-demo.journal'
            journal.write_text('{"unreleased_old_transaction": true}')
            with self.assertRaisesRegex(FlowPersistenceError, 'legacy editor recovery journal'):
                open_flow('demo', root)
            self.assertTrue(journal.exists())
            self.assertEqual(saved['source'], (root / 'flows/demo.py').read_text())


if __name__ == '__main__':
    unittest.main()
