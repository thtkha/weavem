"""Composition is an authoring contract, never a second execution engine."""
from __future__ import annotations

import copy
import unittest

from weavem.composition import CompositionError, emit_flow, validate_composition


def literal(value):
    return {"kind": "literal", "value": value}


def result(step, *path):
    return {"kind": "result", "step": step, "path": list(path)}


def composition(steps, outputs=None):
    return {"schema": 1, "name": "example", "steps": steps,
            "outputs": outputs if outputs is not None else {"answer": result(steps[-1]["id"])}}


class CompositionTests(unittest.TestCase):
    def test_general_dag_has_stable_order_and_explicit_bindings(self):
        value = composition([
            {"id": "join", "task": "join", "arguments": {"left": result("b"), "right": result("c")}},
            {"id": "a", "task": "source", "arguments": {}},
            {"id": "b", "task": "consume", "arguments": {"value": result("a", "items", 0), "limit": literal(2)}},
            {"id": "c", "task": "consume", "arguments": {"value": result("a")}},
        ], {"answer": result("join")})
        plan = validate_composition(value, aliases={"source", "consume", "join"})
        self.assertEqual(plan.order, ("a", "b", "c", "join"))
        source = emit_flow(plan)
        self.assertIn("# weavem-step: \"a\"", source)
        self.assertIn("['items'][0]", source)
        self.assertNotIn(".submit(", source)
        compile(source, "generated.py", "exec")
        self.assertEqual(source, emit_flow(value))

    def test_valid_statement_order_and_empty_flow_are_preserved(self):
        value = composition([
            {"id": "a", "task": "source", "arguments": {}},
            {"id": "b", "task": "consume", "arguments": {"value": result("a")}},
            {"id": "c", "task": "source", "arguments": {}},
        ])
        self.assertEqual(validate_composition(value).order, ("a", "b", "c"))
        source = emit_flow(composition([], {}))
        self.assertIn("return {}", source)
        compile(source, "generated.py", "exec")

    def test_plan_is_detached_from_mutable_input(self):
        value = composition([{"id": "a", "task": "source", "arguments": {"value": literal([1])}}])
        plan = validate_composition(value)
        value["steps"][0]["arguments"]["value"]["value"].append(2)
        self.assertNotIn("[1, 2]", emit_flow(plan))
        exposed = plan.to_mapping()
        exposed["steps"][0]["task"] = "changed"
        self.assertEqual(plan.to_mapping()["steps"][0]["task"], "source")

    def test_invalid_compositions_are_rejected(self):
        base = composition([{"id": "a", "task": "source", "arguments": {}}])
        cases = []
        def changed(edit):
            value = copy.deepcopy(base)
            edit(value)
            cases.append(value)
        changed(lambda v: v.update(schema=2))
        changed(lambda v: v.update(extra=True))
        changed(lambda v: v.update(name="class"))
        changed(lambda v: v["steps"].append(copy.deepcopy(v["steps"][0])))
        changed(lambda v: v["steps"][0]["arguments"].update(value=result("missing")))
        changed(lambda v: v["steps"][0]["arguments"].update(value=result("a")))
        changed(lambda v: v["steps"][0]["arguments"].update(**{"bad-name": literal(1)}))
        changed(lambda v: v["steps"][0]["arguments"].update(value=literal(float("nan"))))
        changed(lambda v: v["steps"][0]["arguments"].update(value=literal((1, 2))))
        changed(lambda v: v["outputs"].update(answer=result("a", -1)))
        changed(lambda v: v["outputs"].update(answer=result("a", True)))
        changed(lambda v: v["outputs"].update(answer=result("missing")))
        changed(lambda v: v["outputs"].update(answer=literal(1)))
        for value in cases:
            with self.subTest(value=value), self.assertRaises(CompositionError):
                validate_composition(value)
        with self.assertRaises(CompositionError):
            validate_composition(base, aliases={"other"})

    def test_cycle_is_not_misinterpreted_as_a_pipeline(self):
        value = composition([
            {"id": "a", "task": "x", "arguments": {"x": result("b")}},
            {"id": "b", "task": "x", "arguments": {"x": result("a")}},
        ])
        with self.assertRaisesRegex(CompositionError, "cycle"):
            validate_composition(value)

    def test_complete_interface_checks_named_call_constraints_only(self):
        value = composition([{"id": "a", "task": "source", "arguments": {}}])
        from weavem.interfaces import source_interface
        interface = source_interface('def run(value): pass')
        with self.assertRaisesRegex(CompositionError, "required"):
            validate_composition(value, interfaces={"source": interface})
        value["steps"][0]["arguments"]["value"] = literal("not-typechecked")
        validate_composition(value, interfaces={"source": interface})
        interface = source_interface('def run(value, /): pass')
        with self.assertRaisesRegex(CompositionError, "positional"):
            validate_composition(value, interfaces={"source": interface})
        validate_composition(value, interfaces={'source': source_interface('@decorator\ndef run(value): pass')})
        value["steps"][0]["arguments"] = {"extra": literal(1)}
        validate_composition(value, interfaces={"source": source_interface('def run(**kwargs): pass')})

    def test_frozen_published_manifest_interface_is_accepted(self):
        from weavem.contracts import Manifest
        from weavem.interfaces import source_interface
        manifest = Manifest(schema=2, task_id='test.call', version='1', backend='python',
                            module_leaf='_weavem_test', export='run', artifact_name='_weavem_test.py',
                            artifact_sha256='1' * 64, artifact_size=0, source_digest='2' * 64,
                            python_cache_tag='cpython-314', platform='linux-x86_64', ext_suffix=None,
                            interface=source_interface('def run(value): pass'))
        value = composition([{'id': 'a', 'task': 'source', 'arguments': {'value': literal(1)}}])
        validate_composition(value, interfaces={'source': manifest.interface})
        value['steps'][0]['arguments'] = {}
        with self.assertRaisesRegex(CompositionError, 'required'):
            validate_composition(value, interfaces={'source': manifest.interface})

    def test_export_name_cannot_shadow_a_generated_task_binding(self):
        value = composition([{'id': 'a', 'task': 'source', 'arguments': {}}])
        source = emit_flow(value, export='_weavem_task_1')
        self.assertIn('_weavem_task_2 = task(', source)
        self.assertIn('def _weavem_task_1():', source)
        self.assertIn('_weavem_task_2()', source)

    def test_python_literal_rendering_does_not_inject_source(self):
        attack = "'); __import__('os').system('false'); ('"
        value = composition([{"id": "a", "task": "source", "arguments": {"text": literal(attack)}}])
        parsed = __import__("ast").parse(emit_flow(value))
        self.assertEqual(len(parsed.body), 3)  # import, task binding, flow function


if __name__ == "__main__":
    unittest.main()
