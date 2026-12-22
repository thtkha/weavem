"""Opt-in facts never become a second execution or retry authority."""
from __future__ import annotations

from _support import workspace
from pathlib import Path
from contextlib import redirect_stderr
from io import StringIO
import json
import unittest

from test_store_runtime import stage
from weavem.store import LocalStore


class CoreObservationTests(unittest.TestCase):
    def test_task_facts_preserve_results_and_do_not_include_payloads(self):
        from weavem import observe, task, TaskError
        self.assertTrue(issubclass(TaskError, Exception))
        with workspace() as raw:
            root = Path(raw); store = LocalStore(root / 'store')
            store.publish(stage(root / 'task', task_id='observe.value'))
            wrapped = task('observe.value', '1.0.0', store=store)
            self.assertEqual(42, wrapped.fn(21))
            events = []
            with observe(events.append) as scope:
                self.assertEqual(42, wrapped.fn(21))
            self.assertEqual([], scope.observer_errors)
            self.assertEqual(['task.invocation.started', 'task.resolved', 'task.invocation.completed'], [item['event'] for item in events])
            self.assertTrue(all(item['schema'] == 1 for item in events))
            self.assertEqual(1, len({item['invocation_id'] for item in events}))
            self.assertTrue(all(not {'args', 'kwargs', 'result', 'value', 'error_message'} & item.keys() for item in events))
            json.dumps(events, allow_nan=False)

    def test_observer_failure_is_bounded_and_does_not_change_original_exception(self):
        from weavem import observe, task
        with workspace() as raw:
            root = Path(raw); store = LocalStore(root / 'store')
            store.publish(stage(root / 'task', task_id='observe.failed', source=b'def run(value):\n raise ValueError("original failure")\n'))
            wrapped = task('observe.failed', '1.0.0', store=store)
            def broken(event): raise RuntimeError('x' * 10000)
            with observe(broken) as scope:
                for _ in range(30):
                    with self.assertRaisesRegex(ValueError, 'original failure'):
                        wrapped.fn(1)
            self.assertEqual(64, len(scope.observer_errors))
            self.assertTrue(all(item['code'] == 'observer.failed' for item in scope.observer_errors))
            self.assertTrue(all(len(item['message'].encode()) <= 4096 for item in scope.observer_errors))
            events = []
            with observe(events.append):
                with self.assertRaisesRegex(ValueError, 'original failure'):
                    wrapped.fn(1)
            self.assertEqual('task.invocation.failed', events[-1]['event'])
            self.assertEqual('ValueError', events[-1]['error_type'])

    def test_callback_process_control_is_not_suppressed_and_nested_scopes_reset(self):
        from weavem import observe, task
        with workspace() as raw:
            root = Path(raw); store = LocalStore(root / 'store')
            store.publish(stage(root / 'task', task_id='observe.control'))
            wrapped = task('observe.control', '1.0.0', store=store)
            for error in (KeyboardInterrupt, SystemExit):
                def stop(event): raise error()
                with observe(stop), self.assertRaises(error): wrapped.fn(1)
            outer, inner = [], []
            with observe(outer.append):
                wrapped.fn(1)
                with observe(inner.append): wrapped.fn(1)
                wrapped.fn(1)
            self.assertEqual(6, len(outer)); self.assertEqual(3, len(inner))
            wrapped.fn(1)
            self.assertEqual(6, len(outer))

    def test_observers_are_synchronous_and_do_not_recursively_observe_callbacks(self):
        from weavem import observe
        from weavem.observation import _emit
        for callback in (None, 5):
            with self.assertRaises(TypeError):
                with observe(callback): pass
        async def asynchronous(event): pass
        with self.assertRaises(TypeError):
            with observe(asynchronous): pass
        seen = []
        def callback(event):
            seen.append(event)
            _emit('callback.internal')
        with observe(callback) as scope:
            _emit('example.fact')
        self.assertEqual(['example.fact'], [item['event'] for item in seen])
        self.assertEqual([], scope.observer_errors)

    def test_existing_cli_scaffold_uses_custom_root_and_remains_testable(self):
        from weavem.cli import main
        from weavem.config import resolve_project
        from weavem.flow_sources import flow_metadata_path
        with workspace() as raw:
            root = Path(raw)
            (root / 'weavem.toml').write_text('[weavem]\nflow_paths=["pipelines", "other"]\n')
            self.assertEqual(0, main(['--project', str(root), 'flow', 'new', 'delivery']))
            self.assertTrue((root / 'pipelines' / 'delivery.py').is_file())
            self.assertFalse((root / 'flows').exists())
            self.assertEqual(0, main(['--project', str(root), 'flow', 'validate', 'delivery']))
            self.assertEqual(0, main(['--project', str(root), 'flow', 'test', 'delivery']))
            # An unrelated ambiguous name must not disable the healthy selected flow.
            for directory in ('pipelines', 'other'):
                (root / directory).mkdir(exist_ok=True)
                (root / directory / 'duplicate.toml').write_text('')
            self.assertEqual(root / 'pipelines' / 'delivery.toml', flow_metadata_path(resolve_project(root), 'delivery'))
            self.assertEqual(0, main(['--project', str(root), 'flow', 'validate', 'delivery']))
            with redirect_stderr(StringIO()):
                self.assertEqual(2, main(['--project', str(root), 'flow', 'new', 'duplicate']))
            self.assertFalse((root / 'pipelines' / 'duplicate.py').exists())


class CoreObservationPrefectTests(unittest.TestCase):
    def test_observation_and_broken_observer_preserve_prefect_retry_counts(self):
        from prefect.testing.utilities import prefect_test_harness
        from weavem import flow, observe, task
        with workspace() as raw:
            root = Path(raw); store = LocalStore(root / 'store'); counter = root / 'attempts'
            source = (f'from pathlib import Path\nCOUNTER=Path({str(counter)!r})\n'
                      'def run(value):\n'
                      '    count=int(COUNTER.read_text())+1 if COUNTER.exists() else 1\n'
                      '    COUNTER.write_text(str(count))\n'
                      '    if count == 1: raise RuntimeError("retry once")\n'
                      '    return value * 2\n').encode()
            store.publish(stage(root / 'task', task_id='observe.retry', source=source))
            wrapped = task('observe.retry', '1.0.0', store=store, retries=1, retry_delay_seconds=0)
            @flow
            def run_flow(): return wrapped(21)
            with prefect_test_harness():
                self.assertEqual(42, run_flow())
                self.assertEqual('2', counter.read_text())
                counter.unlink(); events = []
                with observe(events.append) as scope:
                    self.assertEqual(42, run_flow())
                self.assertEqual('2', counter.read_text())
                self.assertEqual([], scope.observer_errors)
                self.assertEqual(2, len([item for item in events if item['event'] == 'task.invocation.started']))
                self.assertEqual(1, len([item for item in events if item['event'] == 'task.invocation.failed']))
                counter.unlink()
                def broken(event): raise ValueError('observer failed')
                with observe(broken) as scope:
                    self.assertEqual(42, run_flow())
                self.assertEqual('2', counter.read_text())
                self.assertTrue(scope.observer_errors)

    def test_published_alias_pins_and_observation_propagate_through_submit(self):
        from prefect.testing.utilities import prefect_test_harness
        from weavem import observe
        from weavem.bindings import manifest_digest
        from weavem.flows import build_flow, load_flow, publish_flow
        with workspace() as raw:
            root = Path(raw); store = LocalStore(root / 'task-store')
            ref = store.publish(stage(root / 'task', task_id='observe.submitted'))
            (root / 'weavem.toml').write_text('[tasks.double]\nrelease="observe.submitted==1.0.0"\nsource="task-store"\nmanifest_sha256="' + manifest_digest(ref.manifest_path) + '"\n')
            (root / 'flows').mkdir()
            (root / 'flows' / 'submitted.toml').write_text('[flow]\nflow_id="observe.submitted_flow"\nversion="1.0.0"\nsource="submitted.py"\nexport="submitted"\ntasks=["double"]\n')
            (root / 'flows' / 'submitted.py').write_text('from weavem import flow, task\ndouble=task("double")\n@flow\ndef submitted(value):\n    one=double.submit(value)\n    two=double.submit(value+1)\n    return [one.result(), two.result()]\n')
            tests = root / 'tests' / 'flows' / 'submitted'; tests.mkdir(parents=True)
            (tests / 'test_source.py').write_text('import unittest\nfrom flows.submitted import submitted\nclass T(unittest.TestCase):\n def test_export(self): self.assertTrue(callable(submitted))\n')
            candidate = build_flow('submitted', project=root)
            publish_flow(candidate, store=store)
            events = []
            with prefect_test_harness(), observe(events.append) as scope:
                loaded = load_flow('observe.submitted_flow', '1.0.0', store=store)
                self.assertEqual([42, 44], loaded(21))
            self.assertEqual([], scope.observer_errors)
            task_events = [item for item in events if item['event'] == 'task.invocation.completed']
            self.assertEqual(2, len(task_events))
            self.assertEqual({'double'}, {item['task'] for item in task_events})
            self.assertIn('flow.loaded', [item['event'] for item in events])
            self.assertIn('flow.invocation.completed', [item['event'] for item in events])
            json.dumps(events, allow_nan=False)

    def test_custom_root_generated_tests_build_against_captured_snapshot(self):
        from weavem.cli import main
        from weavem.flows import build_flow
        with workspace() as raw:
            root = Path(raw)
            (root / 'weavem.toml').write_text('[weavem]\nflow_paths=["pipelines"]\n')
            self.assertEqual(0, main(['--project', str(root), 'flow', 'new', 'delivery']))
            candidate = build_flow('delivery', project=root)
            self.assertTrue(candidate.manifest_path.is_file())
            self.assertFalse((root / 'flows').exists())


class CoreFlowSnapshotTests(unittest.TestCase):
    def _project(self, root):
        (root / 'weavem.toml').write_text('[weavem]\n')
        (root / 'flows').mkdir()
        metadata = '[flow]\nflow_id="snapshot.example"\nversion="1.0.0"\nsource="example.py"\nexport="example"\ntasks=[]\n'
        (root / 'flows' / 'example.toml').write_text(metadata)
        return metadata

    def test_runtime_preserves_python_encoding_and_source_size_support(self):
        from weavem.flows import load_local_flow
        with workspace() as raw:
            root = Path(raw); self._project(root)
            source = root / 'flows' / 'example.py'
            source.write_bytes('# coding: latin-1\nfrom weavem import flow\n@flow\ndef example(): return "café"\n'.encode('latin-1'))
            self.assertEqual('café', load_local_flow('example', project=root).fn())
            source.write_text('from weavem import flow\n@flow\ndef example(): return 3\n#' + 'x' * (1024 * 1024))
            self.assertEqual(3, load_local_flow('example', project=root).fn())

    def test_runtime_recovers_interrupted_authoring_before_loading_snapshot(self):
        from unittest.mock import patch
        from weavem import authoring
        from weavem.flows import load_local_flow
        with workspace() as raw:
            root = Path(raw); metadata = self._project(root)
            source = 'from weavem import flow\n@flow\ndef example(): return 1\n'
            (root / 'flows' / 'example.py').write_text(source)
            saved = authoring.read_flow('example', root)
            original = authoring.os.replace
            calls = 0
            def interrupted(source, destination):
                nonlocal calls
                calls += 1
                if calls == 3: raise OSError('commit interrupted')
                return original(source, destination)
            with patch.object(authoring.os, 'replace', side_effect=interrupted), patch.object(
                    authoring, '_recover_journal', side_effect=[None, OSError('recovery interrupted')]):
                with self.assertRaisesRegex(authoring.AuthoringError, 'journal retained'):
                    authoring.write_flow('example', source.replace('return 1', 'return 2'), metadata.replace('1.0.0', '1.0.1'), saved.revision, root)
            self.assertTrue(list((root / 'flows').glob('.*.journal')))
            self.assertEqual(1, load_local_flow('example', project=root).fn())
            self.assertFalse(list((root / 'flows').glob('.*.journal')))
            self.assertEqual(saved.revision, authoring.read_flow('example', root).revision)

    def test_snapshot_lock_is_released_before_user_module_import(self):
        from weavem.flows import load_local_flow
        with workspace() as raw:
            root = Path(raw); self._project(root)
            # Nonblocking acquisition fails immediately rather than hanging
            # the test if a regression holds the lock during user imports.
            (root / 'flows' / 'example.py').write_text('from weavem import flow\nimport os, fcntl\n'
                f'descriptor=os.open({str(root / "flows")!r}, os.O_RDONLY | os.O_DIRECTORY)\n'
                'try: fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)\n'
                'finally: os.close(descriptor)\n@flow\ndef example(): return 5\n')
            self.assertEqual(5, load_local_flow('example', project=root).fn())
