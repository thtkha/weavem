"""Byte-local edits for Python already recognized by the editor parser."""
from __future__ import annotations

import ast
from bisect import bisect_left
from io import StringIO
import json
import re
import token
import tokenize

from .editor_graph import graph_composition


_NODE = re.compile(r"#\s*weavem-(?:node|step):\s*(.+?)\s*$")
_EDGES = re.compile(r"#\s*weavem-edges:\s*(.+?)\s*$")
_NEWLINE = re.compile(rb"\r\n|\n|\r")


class SourceEditError(ValueError):
    """The requested patch has no unambiguous byte-local representation."""


class _Source:
    def __init__(self, raw: bytes):
        self.raw = raw
        self.lines = _NEWLINE.split(raw)
        self.starts = [0, *(match.end() for match in _NEWLINE.finditer(raw))]
        self.tokens = []
        self.decoded = [line.decode("utf-8") for line in self.lines]
        self.byte_columns = {}
        normalized = "\n".join(self.decoded)
        for item in tokenize.generate_tokens(StringIO(normalized).readline):
            if item.type not in {tokenize.COMMENT, token.OP, token.NAME, token.STRING, token.NUMBER}:
                continue
            start = self._token_position(item.start)
            end = self._token_position(item.end)
            self.tokens.append((start, end, item.type, item.string))
        self.positions = [item[0] for item in self.tokens]
        self.edits = []

    def _token_position(self, position):
        line, column = position
        index = line - 1
        text = self.decoded[index]
        if not text.isascii():
            if index not in self.byte_columns:
                offsets = [0]
                for character in text:
                    offsets.append(offsets[-1] + len(character.encode("utf-8")))
                self.byte_columns[index] = offsets
            column = self.byte_columns[index][column]
        return self.starts[index] + column

    def span(self, node):
        return (self.starts[node.lineno - 1] + node.col_offset,
                self.starts[node.end_lineno - 1] + node.end_col_offset)

    def between(self, start, end):
        first = bisect_left(self.positions, start)
        return self.tokens[first:bisect_left(self.positions, end)]

    def leading(self, line):
        """Return the block above a statement, with real standalone comments."""
        first = line - 1
        comments = []
        while first:
            previous = first - 1
            if self.lines[previous].strip():
                start = self.starts[previous]
                tokens = self.between(start, self.starts[first])
                if len(tokens) != 1 or tokens[0][2] != tokenize.COMMENT:
                    break
                comments.append(tokens[0])
            first = previous
        return self.starts[first], list(reversed(comments))

    def newline(self, line):
        index = min(line - 1, len(self.starts) - 2)
        if index < 0:
            return b"\n"
        return self.raw[self.starts[index] + len(self.lines[index]):self.starts[index + 1]]

    def replace(self, start, end, replacement, *, marker=False):
        if not marker and any(kind == tokenize.COMMENT for _, _, kind, _ in self.between(start, end)):
            raise SourceEditError("the requested edit would discard a Python comment")
        self.edits.append((start, end, replacement))

    def entries(self, container):
        """Find the exact significant spans of a call or dictionary's entries."""
        start, end = self.span(container)
        depth = 0
        entries, element = [], []
        # A call's last closing parenthesis belongs to the argument list.
        tokens = self.between(start, end)
        if isinstance(container, ast.Call):
            depth = 1
            for index in range(len(tokens) - 2, -1, -1):
                _, _, kind, text = tokens[index]
                if kind != token.OP:
                    continue
                if text in {")", "]", "}"}:
                    depth += 1
                elif text in {"(", "[", "{"}:
                    depth -= 1
                    if not depth:
                        tokens = tokens[index:]
                        break
        depth = 0
        for left, right, kind, text in tokens:
            if kind == tokenize.COMMENT:
                continue
            separator = kind == token.OP and depth == 1 and text in {",", ")", "}"}
            if separator:
                if element:
                    entries.append((element[0][0], element[-1][1], (left, right) if text == "," else None))
                    element = []
            elif depth:
                element.append((left, right))
            if kind == token.OP:
                if text in {"(", "[", "{"}:
                    depth += 1
                elif text in {")", "]", "}"}:
                    depth -= 1
        return entries, tokens[0][1]

    def update_entries(self, container, old, new, additions):
        entries, opening = self.entries(container)
        if len(entries) != len(old):
            raise SourceEditError("the Python argument or result delimiters are ambiguous")
        retained = {key: entry for key, entry in zip(old, entries) if key in new}
        for key, (start, end, comma) in zip(old, entries):
            if key not in new:
                self.replace(start, end, b"")
                if comma:
                    self.replace(*comma, b"")
        pending = []
        for key in new:
            if key not in retained:
                pending.append(additions[key])
            elif pending:
                self.replace(retained[key][0], retained[key][0], b", ".join(pending) + b", ")
                pending = []
        if pending:
            position = next(reversed(retained.values()))[1] if retained else opening
            self.replace(position, position, (b", " if retained else b"") + b", ".join(pending))

    def finish(self):
        limit = len(self.raw)
        pieces = []
        # Combine insertions at the same offset in the order they were planned.
        for start, end, replacement in reversed(sorted(self.edits, key=lambda edit: edit[:2])):
            if end > limit:
                raise SourceEditError("overlapping edits in Python source")
            pieces.extend([self.raw[end:limit], replacement])
            limit = start
        return self.raw[:limit] + b"".join(reversed(pieces))


def statement_markers(raw, statements):
    """Recognize only standalone comment tokens adjacent to a statement."""
    source = _Source(raw)
    ids, edges = {}, {}
    for statement in statements:
        _, comments = source.leading(statement.lineno)
        for _, _, _, text in comments:
            node, edge = _NODE.fullmatch(text), _EDGES.fullmatch(text)
            if node:
                value = json.loads(node[1])
                if statement.lineno in ids or not isinstance(value, str) or not value:
                    raise SourceEditError("ambiguous or invalid weavem node identifier")
                ids[statement.lineno] = value
            elif edge:
                value = json.loads(edge[1])
                if (statement.lineno in edges or not isinstance(value, dict)
                        or any(not isinstance(identifier, str) or not identifier for identifier in value.values())):
                    raise SourceEditError("ambiguous or invalid weavem edge identifiers")
                edges[statement.lineno] = value
    return ids, edges


def _literal_equal(left, right):
    return json.dumps(left, ensure_ascii=True) == json.dumps(right, ensure_ascii=True)


def _expression(binding, variables):
    if binding["kind"] == "literal":
        return repr(binding["value"])
    return variables[binding["step"]] + "".join(f"[{part!r}]" for part in binding["path"])


def patch_source(document, current, plan):
    raw = document.source.encode("utf-8")
    syntax = ast.parse(raw, filename=document.spec.source)
    source = _Source(raw)
    function = next(item for item in syntax.body if isinstance(item, ast.FunctionDef))
    assignments = dict(zip((node["id"] for node in current["nodes"]), function.body[:-1]))
    returned = function.body[-1]
    wanted = graph_composition(plan)
    steps = {step["id"]: step for step in wanted["steps"]}
    if [node for node in assignments if node in steps] != [node for node in plan.order if node in assignments]:
        raise SourceEditError("the edit would reorder existing Python task statements")

    bindings = {item.value.args[0].value: item.targets[0].id
                for item in syntax.body if isinstance(item, ast.Assign)}
    variables = {node: statement.targets[0].id for node, statement in assignments.items()}
    # Avoid shadowing authored names, including those of removed nodes.
    reserved = set(variables.values()) | set(bindings.values()) | {function.name, "flow", "task"}

    def allocate(prefix):
        index = 1
        while f"{prefix}{index}" in reserved:
            index += 1
        name = f"{prefix}{index}"
        reserved.add(name)
        return name

    new_aliases = []
    for node in plan.order:
        alias = steps[node]["task"]
        if alias not in bindings:
            bindings[alias] = allocate("_weavem_task_")
            new_aliases.append(alias)
        if node not in variables:
            variables[node] = allocate("_weavem_step_")
    if new_aliases:
        decorator_line = function.decorator_list[0].lineno
        anchor, _ = source.leading(decorator_line)
        newline = source.newline(decorator_line)
        declarations = [f"{bindings[alias]} = task({alias!r})".encode("utf-8") for alias in new_aliases]
        source.replace(anchor, anchor, newline + newline.join(declarations) + newline)

    original_edges = {(edge["target"], edge["argument"]): edge for edge in current["edges"]}
    proposed_edges = {(edge.target, edge.argument): edge.id for edge in plan.edges}
    old_nodes = {node["id"]: node for node in current["nodes"]}
    _, edge_markers = statement_markers(raw, assignments.values())
    ordinal = 0
    pending = []
    for node in plan.order:
        step = steps[node]
        arguments = step["arguments"]
        rendered = {key: _expression(binding, variables).encode("utf-8") for key, binding in arguments.items()}
        assignment = assignments.get(node)
        existing = {} if assignment is None else {item.arg: item for item in assignment.value.keywords}
        order = [key for key in existing if key in arguments] + [key for key in arguments if key not in existing]
        old_markers = {} if assignment is None else edge_markers.get(assignment.lineno, {})
        markers = {}
        for key in order:
            edge_id = proposed_edges.get((node, key))
            if edge_id is not None:
                ordinal += 1
                if key in old_markers or edge_id != f"edge-{ordinal}":
                    markers[key] = edge_id
        encoded_markers = ("# weavem-edges: " + json.dumps(markers, ensure_ascii=True)).encode()
        if assignment is None:
            if markers:
                pending.append(encoded_markers)
            pending.append(("# weavem-step: " + json.dumps(node, ensure_ascii=True)).encode())
            call = ", ".join(f"{key}={rendered[key].decode('utf-8')}" for key in order)
            pending.append(f"{variables[node]} = {bindings[step['task']]}({call})".encode("utf-8"))
            continue

        anchor, comments = source.leading(assignment.lineno)
        indent = source.lines[assignment.lineno - 1][:assignment.col_offset]
        if pending or markers != old_markers:
            if indent.strip():
                raise SourceEditError("the edit needs its own Python task line")
            newline = source.newline(assignment.lineno)
            if pending:
                source.replace(anchor, anchor, b"".join(indent + line + newline for line in pending))
                pending.clear()
            if markers != old_markers:
                marker = next((item for item in comments if _EDGES.fullmatch(item[3])), None)
                if marker is not None:
                    source.replace(marker[0], marker[1], encoded_markers, marker=True)
                elif markers:
                    position = source.starts[assignment.lineno - 1]
                    source.replace(position, position, indent + encoded_markers + newline)

        call = assignment.value
        if call.func.id != bindings[step["task"]]:
            source.replace(*source.span(call.func), bindings[step["task"]].encode())
        if list(existing) != order:
            source.update_entries(call, list(existing), order,
                                  {key: key.encode("utf-8") + b"=" + rendered[key] for key in order})
        for key in existing.keys() & arguments.keys():
            binding = arguments[key]
            old_edge = original_edges.get((node, key))
            unchanged = (key in old_nodes[node]["parameters"]
                         and binding["kind"] == "literal"
                         and _literal_equal(old_nodes[node]["parameters"][key], binding["value"]))
            if old_edge is not None and binding["kind"] == "result":
                unchanged = (old_edge["source"] == binding["step"]
                             and old_edge.get("sourcePath", []) == binding["path"])
            if not unchanged:
                source.replace(*source.span(existing[key].value), rendered[key])

    if pending:
        anchor, _ = source.leading(returned.lineno)
        indent = source.lines[returned.lineno - 1][:returned.col_offset]
        if indent.strip():
            raise SourceEditError("the edit needs its own Python return line")
        newline = source.newline(returned.lineno)
        source.replace(anchor, anchor, b"".join(indent + line + newline for line in pending))
    for node in assignments.keys() - steps.keys():
        assignment = assignments[node]
        start, end = source.span(assignment)
        _, comments = source.leading(assignment.lineno)
        after = source.lines[assignment.end_lineno - 1][assignment.end_col_offset:]
        before = source.lines[assignment.lineno - 1][:assignment.col_offset]
        if before.strip() or after.strip() or any(not (_NODE.fullmatch(item[3]) or _EDGES.fullmatch(item[3]))
                                                  for item in comments):
            raise SourceEditError("removing this task would detach a comment or another statement")
        source.replace(source.starts[assignment.lineno - 1], end, b"")
        for marker in comments:
            source.replace(marker[0], marker[1], b"", marker=True)

    old_outputs = [key.value for key in returned.value.keys]
    outputs = list(wanted["outputs"])
    if old_outputs != outputs:
        source.update_entries(returned.value, old_outputs, outputs,
                              {key: f"{key!r}: {variables[key]}".encode("utf-8") for key in outputs})
    return source.finish(), new_aliases
