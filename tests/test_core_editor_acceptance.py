"""Source-order tracing must use persisted step identities, not canvas order."""
from pathlib import Path
import sys
import unittest

from weavem.editor_worker import _GeneratedFlowTrace


class CoreEditorTraceAcceptanceTests(unittest.TestCase):
    def test_core_step_markers_trace_fanout_join_when_canvas_order_is_reversed(self):
        source = '''def diamond():
    # weavem-step: "a"
    first = seed()
    # weavem-step: "b"
    second = twice(first)
    # weavem-step: "c"
    third = increment(first)
    # weavem-step: "d"
    last = join(second, third)
    return last
'''
        filename = Path("core-editor-trace.py")
        namespace = {"seed": lambda: 7, "twice": lambda value: value * 2,
                     "increment": lambda value: value + 3,
                     "join": lambda left, right: left + right}
        exec(compile(source, str(filename), "exec"), namespace)
        events = []
        graph = {"nodes": [{"id": step} for step in ("d", "c", "b", "a")]}
        trace = _GeneratedFlowTrace(source, filename, "diamond", graph, events.append)
        previous = sys.gettrace()
        try:
            sys.settrace(trace)
            self.assertEqual(24, namespace["diamond"]())
        finally:
            sys.settrace(previous)
        completed = [item for item in events if item["status"] == "completed"]
        self.assertEqual(["a", "b", "c", "d"], [item["nodeId"] for item in completed])
        self.assertEqual([7, 14, 10, 24], [item["value"]["value"] for item in completed])
        self.assertEqual(["a", "b", "c", "d"],
                         [item["nodeId"] for item in events if item["status"] == "running"])


if __name__ == "__main__":
    unittest.main()
