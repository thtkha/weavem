"""Revision-aware ordinary source writes, independent of the visual editor."""
from __future__ import annotations

import json
import base64
import hashlib
from concurrent.futures import ThreadPoolExecutor
import threading
from pathlib import Path
from unittest.mock import patch
import unittest

from _support import workspace
from weavem.authoring import AuthoringError, FlowConflictError, read_flow, write_flow


SOURCE = "# hand-authored comment\nfrom weavem import flow\n\n@flow\ndef example():\n    return {'answer': 42}\n"
METADATA = '[flow]\nschema = 1\nflow_id = "demo.example"\nversion = "1.0.0"\nsource = "example.py"\nexport = "example"\ntasks = []\n'


class AuthoringTests(unittest.TestCase):
    def project(self, root):
        (root / 'weavem.toml').write_text('[weavem]\nstore = "task-store"\nwork_dir = ".artifacts"\n')
        return root

    def test_new_read_and_unchanged_write_preserve_exact_source(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            saved = write_flow('example', SOURCE, METADATA, None, root)
            self.assertEqual(saved.source, SOURCE)
            self.assertEqual(saved.metadata, METADATA)
            self.assertEqual(saved.spec.source, 'example.py')
            self.assertEqual(read_flow('example', root).revision, saved.revision)
            again = write_flow('example', SOURCE, METADATA, saved.revision, root)
            self.assertEqual(again.revision, saved.revision)
            with self.assertRaises(FlowConflictError):
                write_flow('example', SOURCE, METADATA, None, root)

    def test_stale_source_and_companion_edits_are_not_overwritten(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            companion = 'example.layout.json'
            saved = write_flow('example', SOURCE, METADATA, None, root, companions={companion: b'{"x":1}'})
            snapshot = read_flow('example', root, companion_names=(companion,))
            self.assertEqual(snapshot.revision, saved.revision)
            (root / 'flows' / companion).write_bytes(b'{"x":2}')
            with self.assertRaises(FlowConflictError):
                write_flow('example', SOURCE, METADATA, snapshot.revision, root,
                           companions={companion: b'{"x":3}'})
            self.assertEqual((root / 'flows' / companion).read_bytes(), b'{"x":2}')
            plain = read_flow('example', root)
            (root / 'flows' / 'example.py').write_text(SOURCE + '# external\n')
            with self.assertRaises(FlowConflictError):
                write_flow('example', SOURCE, METADATA, plain.revision, root)

    def test_advanced_python_is_not_forced_into_a_composition(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            source = 'from weavem import flow\n@flow\ndef example():\n    return [x * 2 for x in range(4) if x]\n'
            saved = write_flow('example', source, METADATA, None, root)
            self.assertEqual(read_flow('example', root).source, source)
            self.assertEqual(saved.source, source)

    def test_invalid_source_metadata_and_paths_leave_no_definition(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            for name, source, metadata, companions in [
                ('../other', SOURCE, METADATA, None),
                ('example', 'def broken(', METADATA, None),
                ('example', SOURCE, METADATA.replace('schema = 1', 'schema = 2'), None),
                ('example', SOURCE, METADATA, {'../escape': b'x'}),
                ('example', SOURCE, METADATA, {'other.py': b'x'}),
                ('example', SOURCE, METADATA, {'example.py': b'x'}),
            ]:
                with self.subTest(name=name, companions=companions), self.assertRaises(AuthoringError):
                    write_flow(name, source, metadata, None, root, companions=companions)
            self.assertFalse((root / 'flows' / 'example.py').exists())

    def test_custom_source_filename_is_preserved_and_symlinks_rejected(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            metadata = METADATA.replace('source = "example.py"', 'source = "implementation.py"')
            saved = write_flow('example', SOURCE, metadata, None, root)
            self.assertEqual(saved.source_path.name, 'implementation.py')
            changed = SOURCE + '# edit\n'
            saved = write_flow('example', changed, metadata, saved.revision, root)
            self.assertEqual(saved.source, changed)
            saved.source_path.unlink()
            saved.source_path.symlink_to(root / 'weavem.toml')
            with self.assertRaises(AuthoringError):
                read_flow('example', root)

    def test_mid_commit_failure_restores_source_metadata_and_companions(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            companion = 'example.layout.json'
            saved = write_flow('example', SOURCE, METADATA, None, root, companions={companion: b'old'})
            from weavem import authoring
            original = authoring.os.replace
            calls = 0
            def fail_once(source, destination):
                nonlocal calls
                calls += 1
                # Journal, source, then failure on metadata replacement.
                if calls == 3:
                    raise OSError('injected replacement failure')
                return original(source, destination)
            with patch.object(authoring.os, 'replace', side_effect=fail_once):
                with self.assertRaisesRegex(OSError, 'injected'):
                    write_flow('example', SOURCE + '# changed\n', METADATA, saved.revision, root,
                               companions={companion: b'new'})
            recovered = read_flow('example', root, companion_names=(companion,))
            self.assertEqual(recovered.revision, saved.revision)
            self.assertEqual(recovered.source, SOURCE)
            self.assertEqual(recovered.companions[companion], b'old')
            self.assertFalse(list((root / 'flows').glob('*.journal')))

    def test_external_edit_during_staging_is_preserved(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            saved = write_flow('example', SOURCE, METADATA, None, root)
            from weavem import authoring
            original = authoring._stage
            changed = False
            def concurrent(path, content):
                nonlocal changed
                staged = original(path, content)
                if not changed:
                    changed = True
                    saved.source_path.write_text(SOURCE + '# independent edit\n')
                return staged
            with patch.object(authoring, '_stage', side_effect=concurrent):
                with self.assertRaises(FlowConflictError):
                    write_flow('example', SOURCE + '# ours\n', METADATA, saved.revision, root)
            self.assertEqual(saved.source_path.read_text(), SOURCE + '# independent edit\n')

    def test_interrupted_recovery_is_completed_by_next_read(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            saved = write_flow('example', SOURCE, METADATA, None, root)
            from weavem import authoring
            original = authoring.os.replace
            calls = 0
            def fail_once(source, destination):
                nonlocal calls
                calls += 1
                if calls == 3:
                    raise OSError('commit interrupted')
                return original(source, destination)
            with patch.object(authoring.os, 'replace', side_effect=fail_once), patch.object(
                    authoring, '_recover_journal', side_effect=[None, OSError('recovery interrupted')]):
                with self.assertRaisesRegex(AuthoringError, 'journal retained'):
                    write_flow('example', SOURCE + '# new\n', METADATA.replace('1.0.0', '1.0.1'), saved.revision, root)
            self.assertTrue(list((root / 'flows').glob('.*.journal')))
            recovered = read_flow('example', root)
            self.assertEqual(recovered.revision, saved.revision)
            self.assertFalse(list((root / 'flows').glob('.*.journal')))

    def test_concurrent_writers_cannot_both_accept_one_revision(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            saved = write_flow('example', SOURCE, METADATA, None, root)
            barrier = threading.Barrier(2)
            def edit(number):
                barrier.wait()
                try:
                    write_flow('example', SOURCE + f'# writer {number}\n', METADATA, saved.revision, root)
                    return 'saved'
                except FlowConflictError:
                    return 'conflict'
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(edit, (1, 2)))
            self.assertEqual(sorted(results), ['conflict', 'saved'])
            self.assertIn('# writer ', read_flow('example', root).source)

    def _shared_source(self, root):
        from weavem import Project

        saved = write_flow('example', SOURCE, METADATA, None, self.project(root))
        saved.metadata_path.with_name('other.toml').write_text(METADATA.replace('demo.example', 'demo.other'))
        other = read_flow('other', root)
        self.assertEqual(saved.source_path, other.source_path)
        self.assertEqual(SOURCE, other.source)
        self.assertEqual(2, len(Project.open(root).metadata()['flows']))
        self.assertTrue(Project.open(root).inspect()['complete'])
        return saved, other

    def _interrupt_shared_edit(self, saved):
        old = [saved.source.encode(), saved.metadata.encode()]
        new = [saved.source.replace('42', '99').encode(), saved.metadata.replace('1.0.0', '2.0.0').encode()]
        journal = saved.metadata_path.parent / f'.weavem-authoring-{saved.name}.journal'
        journal.write_text(json.dumps({'schema': 1, 'names': [saved.source_path.name, saved.metadata_path.name],
                                       'old': [base64.b64encode(value).decode() for value in old],
                                       'new': [hashlib.sha256(value).hexdigest() for value in new]}))
        saved.source_path.write_bytes(new[0])
        return journal

    def test_shared_source_reads_recover_before_returning_either_definition(self):
        from weavem.flows import load_local_flow

        for first in ('example', 'other'):
            for operation in ('read', 'load'):
                with self.subTest(first=first, operation=operation), workspace() as temporary:
                    root = Path(temporary)
                    saved, other = self._shared_source(root)
                    journal = self._interrupt_shared_edit(saved)
                    if operation == 'read':
                        self.assertEqual(SOURCE, read_flow(first, root).source)
                    else:
                        self.assertEqual({'answer': 42}, load_local_flow(first, project=root).fn())
                    self.assertFalse(journal.exists())
                    self.assertEqual(saved, read_flow('example', root))
                    self.assertEqual(other, read_flow('other', root))

    def test_shared_source_write_recovers_first_and_is_never_rolled_back(self):
        for interrupted in (False, True):
            with self.subTest(interrupted=interrupted), workspace() as temporary:
                root = Path(temporary)
                saved, other = self._shared_source(root)
                if interrupted:
                    self._interrupt_shared_edit(saved)
                changed = SOURCE.replace('42', '73')
                updated = write_flow('other', changed, other.metadata, other.revision, root)
                self.assertEqual(changed, read_flow('example', root).source)
                self.assertEqual(updated, read_flow('other', root))
                self.assertFalse(list(saved.metadata_path.parent.glob('*.journal')))
                with self.assertRaises(FlowConflictError):
                    write_flow('example', SOURCE, saved.metadata, saved.revision, root)
                self.assertEqual(changed, saved.source_path.read_text())

    def test_conflicting_shared_journals_fail_closed_without_recovering_unrelated_files(self):
        with workspace() as temporary:
            root = Path(temporary)
            saved, other = self._shared_source(root)
            separate = write_flow('separate', SOURCE, METADATA.replace('example.py', 'separate.py'), None, root)
            self._interrupt_shared_edit(saved)
            self._interrupt_shared_edit(other)
            before = {path: path.read_bytes() for path in saved.metadata_path.parent.iterdir()}
            self.assertEqual(separate, read_flow('separate', root))
            for name in ('example', 'other'):
                with self.assertRaises(FlowConflictError):
                    read_flow(name, root)
            self.assertEqual(before, {path: path.read_bytes() for path in saved.metadata_path.parent.iterdir()})

    def test_configured_creation_root_replaces_default(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            (root / 'weavem.toml').write_text('[weavem]\nflow_paths=["pipelines", "other"]\n')
            saved = write_flow('example', SOURCE, METADATA, None, root)
            self.assertEqual(saved.source_path.parent, root / 'pipelines')
            self.assertFalse((root / 'flows').exists())
            self.assertEqual(read_flow('example', root).source, SOURCE)

    def test_corrupt_or_foreign_journal_never_overwrites_files(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            saved = write_flow('example', SOURCE, METADATA, None, root)
            journal = root / 'flows' / '.weavem-authoring-example.journal'
            journal.write_text('{"schema":1,"names":["../outside.py","example.toml"],"old":[null,null],"new":[null,null]}')
            with self.assertRaisesRegex(AuthoringError, 'invalid recovery'):
                read_flow('example', root)
            self.assertEqual(saved.source_path.read_text(), SOURCE)
            journal.unlink()

    def test_foreign_edit_conflicting_with_recovery_is_preserved(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            saved = write_flow('example', SOURCE, METADATA, None, root)
            journal = root / 'flows' / '.weavem-authoring-example.journal'
            old = [SOURCE.encode(), METADATA.encode()]
            new = [(SOURCE + '# intended\n').encode(), METADATA.encode()]
            journal.write_text(json.dumps({'schema': 1, 'names': ['example.py', 'example.toml'],
                                          'old': [base64.b64encode(value).decode() for value in old],
                                          'new': [hashlib.sha256(value).hexdigest() for value in new]}))
            foreign = SOURCE + '# foreign independent edit\n'
            saved.source_path.write_text(foreign)
            with self.assertRaisesRegex(FlowConflictError, 'foreign edits'):
                read_flow('example', root)
            self.assertEqual(saved.source_path.read_text(), foreign)
            self.assertTrue(journal.exists())

    def test_completed_transaction_journal_is_finalized_not_rolled_back(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            saved = write_flow('example', SOURCE, METADATA, None, root)
            changed = SOURCE + '# completely committed\n'
            saved.source_path.write_text(changed)
            journal = root / 'flows' / '.weavem-authoring-example.journal'
            old = [SOURCE.encode(), METADATA.encode()]
            new = [changed.encode(), METADATA.encode()]
            journal.write_text(json.dumps({'schema': 1, 'names': ['example.py', 'example.toml'],
                                          'old': [base64.b64encode(value).decode() for value in old],
                                          'new': [hashlib.sha256(value).hexdigest() for value in new]}))
            self.assertEqual(read_flow('example', root).source, changed)
            self.assertFalse(journal.exists())

    def test_companion_can_be_removed_without_losing_source(self):
        with workspace() as temporary:
            root = self.project(Path(temporary))
            name = 'example.notes'
            saved = write_flow('example', SOURCE, METADATA, None, root, companions={name: b'notes'})
            saved = write_flow('example', SOURCE, METADATA, saved.revision, root, companions={name: None})
            self.assertIsNone(saved.companions[name])
            self.assertEqual(saved.source, SOURCE)


if __name__ == '__main__':
    unittest.main()
