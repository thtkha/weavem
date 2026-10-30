"""Generated Python is checked against ordinary handwritten task calls."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

from _support import workspace
from weavem.authoring import write_flow
from weavem.composition import emit_flow
from test_core_composition import composition, literal, result


TASK_SOURCE = '''import json

def run(log, **arguments):
    with open(log, 'a', encoding='utf-8') as output:
        output.write(json.dumps({'task': TASK, 'arguments': arguments}, sort_keys=True) + '\\n')
    if TASK == 'source':
        return {'items': [{'value': 2}], 'unused': [1, 2, 3]}
    if TASK == 'scale':
        return arguments['value'] * arguments['factor']
    if TASK == 'join':
        return {'total': arguments['left'] + arguments['right']}
    if TASK == 'inspect':
        return arguments['value']
    if TASK == 'same':
        return arguments['left'] is arguments['right']
    if TASK == 'fail':
        raise ValueError('authored failure')
'''


@unittest.skipUnless(importlib.util.find_spec('prefect'), 'Prefect is not installed')
class SavedPythonParityTests(unittest.TestCase):
    def make_project(self, root):
        config = '[weavem]\nstore="store"\nwork_dir=".artifacts"\n'
        for alias in ('source', 'scale', 'join', 'fail', 'inspect', 'same'):
            directory = root / 'tasks' / alias
            directory.mkdir(parents=True)
            (directory / 'task.toml').write_text(f'[task]\ntask_id="parity.{alias}"\nversion="1.0.0"\nbackend="python"\n')
            (directory / 'implementation.py').write_text(f'TASK = {alias!r}\n' + TASK_SOURCE)
            config += f'\n[tasks.{alias}]\npath="tasks/{alias}"\n'
        (root / 'weavem.toml').write_text(config)
        return root / 'calls.jsonl'

    def metadata(self, name, tasks):
        return (f'[flow]\nflow_id="parity.{name}"\nversion="1.0.0"\n'
                f'source="{name}.py"\nexport="{name}"\ntasks={json.dumps(tasks)}\n')

    def invoke(self, name, root, log):
        from weavem.flows import load_local_flow
        log.unlink(missing_ok=True)
        value = load_local_flow(name, project=root)()
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        return value, calls

    def test_multistage_fanout_fanin_matches_handwritten_calls_and_counts(self):
        with workspace() as temporary:
            root = Path(temporary)
            log = self.make_project(root)
            # Real native target, not an alternate graph interpreter: both
            # generated and handwritten flows resolve this same compiled task.
            native = root / 'tasks' / 'scale' / 'task.toml'
            native.write_text(native.read_text().replace('backend="python"', 'backend="cython"'))
            def args(**values):
                return {'log': literal(str(log)), **values}
            value = composition([
                {'id': 'a', 'task': 'source', 'arguments': args()},
                {'id': 'b', 'task': 'scale', 'arguments': args(value=result('a', 'items', 0, 'value'), factor=literal(3))},
                {'id': 'c', 'task': 'scale', 'arguments': args(value=result('a', 'items', 0, 'value'), factor=literal(5))},
                {'id': 'd', 'task': 'join', 'arguments': args(left=result('b'), right=result('c'))},
                {'id': 'e', 'task': 'scale', 'arguments': args(value=result('d', 'total'), factor=literal(2))},
                {'id': 'f', 'task': 'scale', 'arguments': args(value=result('d', 'total'), factor=literal(3))},
                {'id': 'g', 'task': 'join', 'arguments': args(left=result('e'), right=result('f'))},
            ], {'answer': result('g')})
            value['name'] = 'generated'
            generated = emit_flow(value)
            write_flow('generated', generated, self.metadata('generated', ['source', 'scale', 'join']), None, root)
            handwritten = f'''from weavem import flow, task
source = task('source')
scale = task('scale')
join = task('join')
@flow
def reference():
    a = source(log={str(log)!r})
    b = scale(log={str(log)!r}, value=a['items'][0]['value'], factor=3)
    c = scale(log={str(log)!r}, value=a['items'][0]['value'], factor=5)
    d = join(log={str(log)!r}, left=b, right=c)
    e = scale(log={str(log)!r}, value=d['total'], factor=2)
    f = scale(log={str(log)!r}, value=d['total'], factor=3)
    g = join(log={str(log)!r}, left=e, right=f)
    return {{'answer': g}}
'''
            write_flow('reference', handwritten, self.metadata('reference', ['source', 'scale', 'join']), None, root)
            actual, calls = self.invoke('generated', root, log)
            expected, expected_calls = self.invoke('reference', root, log)
            self.assertEqual(actual, {'answer': {'total': 80}})
            self.assertEqual(actual, expected)
            self.assertEqual(calls, expected_calls)
            self.assertEqual([call['task'] for call in calls], ['source', 'scale', 'scale', 'join', 'scale', 'scale', 'join'])
            self.assertEqual(sum(call['task'] == 'source' for call in calls), 1)
            self.assertEqual(len(calls), 7)
            # Saving and executing the result uses no editor imports or graph executor.
            self.assertNotIn('weavem.editor', generated)

    def test_whole_result_fanout_reuses_actual_object_without_copying(self):
        with workspace() as temporary:
            root = Path(temporary)
            log = self.make_project(root)
            def args(**values):
                return {'log': literal(str(log)), **values}
            value = composition([
                {'id': 'a', 'task': 'source', 'arguments': args()},
                {'id': 'b', 'task': 'inspect', 'arguments': args(value=result('a'))},
                {'id': 'c', 'task': 'inspect', 'arguments': args(value=result('a'))},
                {'id': 'd', 'task': 'same', 'arguments': args(left=result('b'), right=result('c'))},
            ], {'same_object': result('d'), 'value': result('a')})
            value['name'] = 'generated'
            write_flow('generated', emit_flow(value), self.metadata('generated', ['source', 'inspect', 'same']), None, root)
            reference = f"""from weavem import flow, task
source = task('source')
inspect_value = task('inspect')
same = task('same')
@flow
def reference():
    a = source(log={str(log)!r})
    b = inspect_value(log={str(log)!r}, value=a)
    c = inspect_value(log={str(log)!r}, value=a)
    d = same(log={str(log)!r}, left=b, right=c)
    return {{'same_object': d, 'value': a}}
"""
            write_flow('reference', reference, self.metadata('reference', ['source', 'inspect', 'same']), None, root)
            actual, calls = self.invoke('generated', root, log)
            expected, expected_calls = self.invoke('reference', root, log)
            self.assertEqual(actual, expected)
            self.assertTrue(actual['same_object'])
            self.assertEqual(calls, expected_calls)
            self.assertEqual([call['task'] for call in calls], ['source', 'inspect', 'inspect', 'same'])

    def test_generated_missing_field_preserves_python_exception_and_prior_calls(self):
        with workspace() as temporary:
            root = Path(temporary)
            log = self.make_project(root)
            value = composition([
                {'id': 'a', 'task': 'source', 'arguments': {'log': literal(str(log))}},
                {'id': 'b', 'task': 'scale', 'arguments': {'log': literal(str(log)), 'value': result('a', 'missing'), 'factor': literal(2)}},
            ])
            value['name'] = 'generated'
            write_flow('generated', emit_flow(value), self.metadata('generated', ['source', 'scale']), None, root)
            reference = f'''from weavem import flow, task
source = task('source')
scale = task('scale')
@flow
def reference():
    a = source(log={str(log)!r})
    return scale(log={str(log)!r}, value=a['missing'], factor=2)
'''
            write_flow('reference', reference, self.metadata('reference', ['source', 'scale']), None, root)
            from weavem.flows import load_local_flow
            observed = []
            for name in ('generated', 'reference'):
                log.unlink(missing_ok=True)
                with self.assertRaises(KeyError) as error:
                    load_local_flow(name, project=root)()
                observed.append((error.exception.args, log.read_text()))
            self.assertEqual(observed[0], observed[1])
            self.assertEqual(len(observed[0][1].splitlines()), 1)

    def test_generated_task_failure_preserves_exception_and_stops_downstream_calls(self):
        with workspace() as temporary:
            root = Path(temporary)
            log = self.make_project(root)
            value = composition([
                {'id': 'a', 'task': 'fail', 'arguments': {'log': literal(str(log))}},
                {'id': 'b', 'task': 'scale', 'arguments': {'log': literal(str(log)), 'value': result('a'), 'factor': literal(2)}},
            ])
            value['name'] = 'generated'
            write_flow('generated', emit_flow(value), self.metadata('generated', ['fail', 'scale']), None, root)
            reference = f'''from weavem import flow, task
fail = task('fail')
scale = task('scale')
@flow
def reference():
    a = fail(log={str(log)!r})
    return scale(log={str(log)!r}, value=a, factor=2)
'''
            write_flow('reference', reference, self.metadata('reference', ['fail', 'scale']), None, root)
            from weavem.flows import load_local_flow
            observed = []
            for name in ('generated', 'reference'):
                log.unlink(missing_ok=True)
                with self.assertRaises(ValueError) as error:
                    load_local_flow(name, project=root)()
                observed.append((error.exception.args, log.read_text()))
            self.assertEqual(observed[0], observed[1])
            self.assertEqual(json.loads(observed[0][1])['task'], 'fail')


if __name__ == '__main__':
    unittest.main()
