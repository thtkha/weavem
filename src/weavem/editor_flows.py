"""Project-backed persistence for the local visual flow editor.

Editor flows are ordinary ``flows/<name>.py`` modules plus the normal Weavem
``.toml`` sidecar.  The graph is reconstructed from a deliberately small AST
subset; this module never imports authored flow code to inspect it.
"""
from __future__ import annotations

import ast
import hashlib
import json
import keyword
from pathlib import Path
import re
import tomllib
from typing import Any

from .config import resolve_project
from .editor_graph import EditorGraphError, editor_catalog, graph_composition, validate_graph
from .flow_contracts import FlowSpec
from .contracts import _validate_identity
from .authoring import AuthoringError, FlowConflictError as CoreFlowConflictError, read_flow, write_flow
from .composition import emit_flow

_MAX_SOURCE = 1_000_000
_MAX_LAYOUT = 1_000_000

_NODE_COMMENT = re.compile(r"^\s*#\s*weavem-(?:node|step):\s*(.+?)\s*$")
_EDGE_COMMENT = re.compile(r"^\s*#\s*weavem-edges:\s*(.+?)\s*$")


class FlowPersistenceError(AuthoringError):
    """A flow cannot be safely inspected or saved by the editor."""


class FlowConflictError(CoreFlowConflictError, FlowPersistenceError):
    """Preserve the editor exception boundary while using core conflict safety."""


def _name(name: Any) -> str:
    if (not isinstance(name, str) or Path(name).name != name or not name.isidentifier()
            or keyword.iskeyword(name) or (name.startswith("__") and name.endswith("__"))):
        raise FlowPersistenceError("flow name must be a non-reserved Python identifier")
    try:
        _validate_identity(name, "0.1.0")
    except ValueError as exc:
        raise FlowPersistenceError(str(exc)) from exc
    return name


def _sidecar(metadata: bytes) -> FlowSpec:
    try:
        data = tomllib.loads(metadata.decode("utf-8"))
        return FlowSpec.from_mapping(data.get("flow", data))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, ValueError) as exc:
        raise FlowPersistenceError(f"invalid flow metadata: {exc}") from exc


def _comments(raw: bytes) -> tuple[dict[int, str], dict[int, dict[str, str]]]:
    """Map assignment lines to stable IDs encoded in adjacent generated comments."""
    result: dict[int, str] = {}
    edge_result: dict[int, dict[str, str]] = {}
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeDecodeError as exc:
        raise FlowPersistenceError("flow source must be UTF-8") from exc
    pending: str | None = None
    pending_edges: dict[str, str] | None = None
    for number, line in enumerate(lines, 1):
        edge_match = _EDGE_COMMENT.match(line)
        if edge_match:
            try:
                candidate = json.loads(edge_match.group(1))
            except json.JSONDecodeError as exc:
                raise FlowPersistenceError("invalid weavem edge comment") from exc
            if (not isinstance(candidate, dict) or any(not isinstance(k, str) or not isinstance(v, str) or not v for k, v in candidate.items())):
                raise FlowPersistenceError("invalid weavem edge identifiers")
            pending_edges = candidate
            continue
        match = _NODE_COMMENT.match(line)
        if match:
            try:
                value = json.loads(match.group(1))
            except json.JSONDecodeError as exc:
                raise FlowPersistenceError("invalid weavem node comment") from exc
            if not isinstance(value, str) or not value:
                raise FlowPersistenceError("invalid weavem node identifier")
            pending = value
        elif line.strip() and not line.lstrip().startswith("#"):
            if pending is not None:
                result[number] = pending
                if pending_edges is not None:
                    edge_result[number] = pending_edges
                pending = None
                pending_edges = None
    return result, edge_result


def _literal(node: ast.AST) -> Any:
    try:
        value = ast.literal_eval(node)
    except (ValueError, TypeError, MemoryError, RecursionError) as exc:
        raise FlowPersistenceError("only JSON literal parameters are visually editable") from exc
    # validate_graph is the central JSON value validator.
    return value


def _source_reference(node: ast.expr, variables: dict[str, str]) -> tuple[str, list[str | int]] | None:
    """Return an earlier node and strict literal subscript path, if present."""
    path: list[str | int] = []
    current: ast.expr = node
    while isinstance(current, ast.Subscript):
        try:
            part = ast.literal_eval(current.slice)
        except (ValueError, TypeError, MemoryError, RecursionError):
            return None
        if not isinstance(part, str) and (type(part) is not int or part < 0):
            return None
        path.append(part)
        current = current.value
    if isinstance(current, ast.Name) and current.id in variables:
        return variables[current.id], list(reversed(path))
    return None


def _parse_source(raw: bytes, spec: FlowSpec, catalog: dict[str, Any]) -> dict[str, Any]:
    if len(raw) > _MAX_SOURCE:
        raise FlowPersistenceError("flow source is too large")
    try:
        tree = ast.parse(raw, filename=spec.source)
    except (SyntaxError, UnicodeDecodeError) as exc:
        raise FlowPersistenceError(f"invalid Python flow source: {exc}") from exc
    aliases = set(spec.tasks)
    keys_by_alias = {alias: key for key, alias in catalog["bindings"].items()}
    if not aliases <= keys_by_alias.keys():
        raise FlowPersistenceError("flow task bindings are unavailable in this project")
    binding_vars: dict[str, str] = {}
    function: ast.FunctionDef | None = None
    imported = False
    for statement in tree.body:
        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant) and isinstance(statement.value.value, str):
            continue
        if isinstance(statement, ast.ImportFrom):
            if (statement.module == "weavem" and statement.level == 0
                    and [(item.name, item.asname) for item in statement.names] == [("flow", None), ("task", None)]
                    and not imported and not binding_vars and function is None):
                imported = True
                continue
            raise FlowPersistenceError("only 'from weavem import flow, task' is supported")
        if isinstance(statement, ast.Import):
            raise FlowPersistenceError("imports other than Weavem flow/task are not visually editable")
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name):
            target, value = statement.targets[0].id, statement.value
            if (isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "task"
                    and len(value.args) == 1 and not value.keywords and isinstance(value.args[0], ast.Constant)
                    and isinstance(value.args[0].value, str) and value.args[0].value in aliases):
                if (not imported or function is not None or target in {"flow", "task", spec.export}
                        or target in binding_vars or value.args[0].value in binding_vars.values()):
                    raise FlowPersistenceError("ambiguous or duplicate task binding in flow source")
                binding_vars[target] = value.args[0].value; continue
        if isinstance(statement, ast.FunctionDef) and statement.name == spec.export:
            if function is not None:
                raise FlowPersistenceError("multiple exported flow functions are not visually editable")
            function = statement; continue
        raise FlowPersistenceError("unsupported module-level Python in flow")
    if not imported or function is None or set(binding_vars.values()) != aliases:
        raise FlowPersistenceError("flow does not use the editor-supported task bindings")
    if len(function.decorator_list) != 1 or not isinstance(function.decorator_list[0], ast.Name) or function.decorator_list[0].id != "flow":
        raise FlowPersistenceError("flow must use bare @flow without options")
    if function.returns is not None or getattr(function, "type_params", []):
        raise FlowPersistenceError("annotated/generic flows are not visually editable yet")
    if (function.args.posonlyargs or function.args.args or function.args.kwonlyargs
            or function.args.vararg or function.args.kwarg or function.args.defaults or function.args.kw_defaults):
        raise FlowPersistenceError("parameterized flows are not visually editable yet")
    comments, edge_comments = _comments(raw)
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    variable_ids: dict[str, str] = {}
    returns: ast.Return | None = None
    for position, statement in enumerate(function.body):
        if isinstance(statement, ast.Return):
            if returns is not None or position != len(function.body) - 1:
                raise FlowPersistenceError("flow must have exactly one final return")
            returns = statement; continue
        if (not isinstance(statement, ast.Assign) or len(statement.targets) != 1
                or not isinstance(statement.targets[0], ast.Name) or not isinstance(statement.value, ast.Call)):
            raise FlowPersistenceError("unsupported flow statement")
        call, variable = statement.value, statement.targets[0].id
        if variable in variable_ids or variable in binding_vars or not isinstance(call.func, ast.Name) or call.func.id not in binding_vars or call.args:
            raise FlowPersistenceError("task calls must use a task binding and keyword arguments")
        node_id = comments.get(statement.lineno, variable)
        if node_id in variable_ids.values():
            raise FlowPersistenceError("duplicate editor node identifier")
        parameters: dict[str, Any] = {}
        arguments_seen: set[str] = set()
        for item in call.keywords:
            if item.arg is None or item.arg in arguments_seen:
                raise FlowPersistenceError("expanded or duplicate keyword arguments are not visually editable")
            arguments_seen.add(item.arg)
            parsed_source = _source_reference(item.value, variable_ids)
            if parsed_source is not None:
                source, source_path = parsed_source
                edge = {"id": edge_comments.get(statement.lineno, {}).get(item.arg, f"edge-{len(edges) + 1}"),
                        "source": source, "target": node_id, "argument": item.arg}
                if source_path:
                    edge["sourcePath"] = source_path
                edges.append(edge)
            else:
                parameters[item.arg] = _literal(item.value)
        variable_ids[variable] = node_id
        nodes.append({"id": node_id, "taskKey": keys_by_alias[binding_vars[call.func.id]], "parameters": parameters})
    if returns is None or not nodes or not isinstance(returns.value, ast.Dict):
        raise FlowPersistenceError("flow must contain tasks and return a dictionary of terminal results")
    returned: set[str] = set()
    for key, value in zip(returns.value.keys, returns.value.values):
        if (not isinstance(key, ast.Constant) or not isinstance(key.value, str) or not isinstance(value, ast.Name)
                or value.id not in variable_ids or variable_ids[value.id] != key.value or key.value in returned):
            raise FlowPersistenceError("terminal results must use unique editor node IDs")
        returned.add(key.value)
    outgoing = {node["id"]: 0 for node in nodes}
    for edge in edges: outgoing[edge["source"]] += 1
    terminals = [node_id for node_id, count in outgoing.items() if count == 0]
    if returned != set(terminals) or [key.value for key in returns.value.keys] != terminals:
        raise FlowPersistenceError("return must contain terminal node results in authored task order")
    graph = {"kind": "weavem.graph", "schema": 2 if any(edge.get("sourcePath") for edge in edges) else 1, "name": spec.source[:-3], "nodes": nodes, "edges": edges}
    try:
        validate_graph(graph, resolve_project_root(catalog))
    except EditorGraphError as exc:
        raise FlowPersistenceError(str(exc)) from exc
    return graph

def resolve_project_root(catalog: dict[str, Any]) -> str:
    return catalog["metadata"]["project"]["root"]


def _generated_source(name: str, graph: dict[str, Any], plan) -> str:
    # The core emits all executable statements; only edge identity comments are
    # presentation metadata added here for lossless visual round-trip.
    composition = graph_composition(plan, name=name)
    text = emit_flow(composition, export=name, aliases=plan.aliases.values())
    incoming: dict[str, dict[str, str]] = {}
    for edge in graph['edges']:
        incoming.setdefault(edge['target'], {})[edge['argument']] = edge['id']
    lines = []
    for line in text.splitlines():
        match = _NODE_COMMENT.match(line)
        if match is not None:
            node_id = json.loads(match.group(1))
            if node_id in incoming:
                lines.append('    # weavem-edges: ' + json.dumps(incoming[node_id], sort_keys=True, ensure_ascii=True))
        lines.append(line)
    return '\n'.join(lines) + '\n'


def _metadata(name: str, task_aliases: list[str], old: bytes | None) -> bytes:
    if old is not None:
        spec = _sidecar(old)
        flow_id, version = spec.flow_id, spec.version
    else:
        flow_id, version = name, "0.1.0"
    # JSON strings use TOML-compatible basic-string escapes; Python repr would
    # silently change aliases containing newlines/backslashes in literal TOML.
    aliases = list(dict.fromkeys(task_aliases))
    text = "[flow]\nschema = 1\n"
    for key, value in (("flow_id", flow_id), ("version", version), ("source", spec.source if old is not None else name + ".py"), ("export", spec.export if old is not None else name)):
        text += f"{key} = {json.dumps(value)}\n"
    text += f"tasks = {json.dumps(aliases)}\n"
    return text.encode()


def _read_document(name: str, project):
    config = resolve_project(project)
    from .flow_sources import flow_metadata_path
    metadata_path = flow_metadata_path(config, name)
    legacy = metadata_path.parent / f'.weavem-editor-{name}.journal'
    if legacy.exists() or legacy.is_symlink():
        # An interrupted unreleased prototype transaction must not be ignored
        # or guessed at after changing persistence formats.
        raise FlowPersistenceError('legacy editor recovery journal found; recover using the previous prototype before editing')
    try:
        return read_flow(name, config.root, companion_names=(f'{name}.layout.json',))
    except CoreFlowConflictError as exc:
        raise FlowConflictError(str(exc)) from exc
    except AuthoringError as exc:
        raise FlowPersistenceError(str(exc)) from exc


def list_flows(project: str | Path | None = None) -> list[dict[str, Any]]:
    config = resolve_project(project)
    catalog = editor_catalog(config.root)
    result = []
    by_name: dict[str, list[dict[str, Any]]] = {}
    # Inspection is deliberately resilient: one malformed definition must not
    # prevent the user opening a healthy one or seeing a useful failure reason.
    from .project import Project
    report = Project.open(config.root).inspect()
    for item in report['flows']:
        by_name.setdefault(Path(item['path']).stem, []).append(item)
    for name, definitions in sorted(by_name.items()):
        if len(definitions) != 1:
            result.append({'name': name, 'revision': None, 'editable': False,
                           'reason': f'ambiguous local flow {name}'})
            continue
        try:
            item = open_flow(name, config.root, _catalog=catalog)
            result.append({key: item[key] for key in ('name', 'revision', 'editable', 'reason')})
        except (FlowPersistenceError, FlowConflictError, OSError) as exc:
            result.append({'name': name, 'revision': None, 'editable': False, 'reason': str(exc)})
    return result


def open_flow(name: str, project: str | Path | None = None, *, _catalog: dict[str, Any] | None = None) -> dict[str, Any]:
    name = _name(name)
    document = _read_document(name, project)
    layout_raw = document.companions[f'{name}.layout.json']
    layout_error = None
    try:
        layout = json.loads(layout_raw) if layout_raw is not None else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        layout, layout_error = None, 'Invalid optional flow layout; using automatic positions'
    source, metadata = document.source.encode('utf-8'), document.metadata.encode('utf-8')
    common = {'name': name, 'revision': document.revision,
              'sourceSha256': hashlib.sha256(source).hexdigest(),
              'metadataSha256': hashlib.sha256(metadata).hexdigest(),
              'layout': layout, 'layoutError': layout_error,
              'source': document.source, 'metadata': document.metadata}
    try:
        if document.spec.export != name:
            raise FlowPersistenceError('source/export differs from the flow filename; visual rewriting is unavailable')
        graph = _parse_source(source, document.spec, _catalog or editor_catalog(project))
        graph['name'] = name
        return {**common, 'editable': True, 'reason': None, 'graph': graph}
    except FlowPersistenceError as exc:
        return {**common, 'editable': False, 'reason': str(exc), 'graph': None}


def save_flow(name: str, graph: Any, layout: Any, expected_revision: str | None,
              project: str | Path | None = None) -> dict[str, Any]:
    name = _name(name)
    config = resolve_project(project)
    from .flow_sources import flow_metadata_path
    metadata_path = flow_metadata_path(config, name)
    exists = metadata_path.exists() or metadata_path.is_symlink()
    current = open_flow(name, config.root) if exists else None
    if expected_revision != (current['revision'] if current is not None else None):
        raise FlowConflictError('flow changed on disk; reload before saving')
    if current is not None and not current['editable']:
        raise FlowPersistenceError('refusing to overwrite unsupported handwritten Python')
    plan = validate_graph(graph, config.root)
    if plan.name != name:
        raise FlowPersistenceError('graph name must match flow name')
    unchanged = current is not None and graph == current['graph']
    if unchanged:
        source, metadata = current['source'], current['metadata']
    else:
        source = _generated_source(name, graph, plan)
        old_metadata = current['metadata'].encode('utf-8') if current is not None else None
        metadata = _metadata(name, [plan.aliases[node.task_key] for node in plan.nodes], old_metadata).decode('utf-8')
    if layout is None:
        layout_raw = None
    else:
        try:
            layout_raw = json.dumps(layout, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
        except (TypeError, ValueError, RecursionError) as exc:
            raise FlowPersistenceError('layout must be JSON-compatible') from exc
        if len(layout_raw) > _MAX_LAYOUT:
            raise FlowPersistenceError('flow layout is too large')
    try:
        write_flow(name, source, metadata, expected_revision, config.root,
                   companions={f'{name}.layout.json': layout_raw})
    except CoreFlowConflictError as exc:
        raise FlowConflictError(str(exc)) from exc
    except AuthoringError as exc:
        raise FlowPersistenceError(str(exc)) from exc
    return open_flow(name, config.root)
