"""Validate and execute an editor graph through the normal Weavem runtime.

This module deliberately keeps browser/editor data separate from executable code:
all task selections are checked against the freshly-read project bindings before a
payload is imported or invoked.
"""
from __future__ import annotations

from dataclasses import dataclass
import keyword
import math
from pathlib import Path
from typing import Any, Callable, Mapping

from .bindings import binding_store, manifest_digest, read_bindings
from .config import resolve_project
from .contracts import ContractError
from .editor_hints import interface_parameter_hint, metadata_parameter_hint
from .project import Project
from .runtime import validate_artifact

MAX_NODES = 200
MAX_EDGES = 1_000
MAX_PREVIEW = 4_096


class EditorGraphError(ValueError):
    """An editor graph cannot be safely resolved or executed."""


@dataclass(frozen=True)
class GraphNode:
    id: str
    task_key: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class GraphEdge:
    id: str
    source: str
    target: str
    argument: str
    source_path: tuple[str | int, ...] = ()


@dataclass(frozen=True)
class GraphPlan:
    name: str
    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]
    order: tuple[str, ...]
    aliases: Mapping[str, str]


def _error(message: str) -> EditorGraphError:
    return EditorGraphError(f"editor graph: {message}")


def _project_config(project: Project | str | Path):
    if isinstance(project, Project):
        # Project intentionally exposes metadata, rather than its selection
        # internals. Resolve the freshly reported root to get current bindings.
        return resolve_project(project.inspect()["project"]["root"])
    return resolve_project(project)


def _json_value(value: Any) -> bool:
    if value is None or isinstance(value, (str, bool)):
        return True
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, list):
        return all(_json_value(item) for item in value)
    if isinstance(value, dict):
        return all(isinstance(key, str) and _json_value(item) for key, item in value.items())
    return False


def _argument(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value or not value.isidentifier() or keyword.iskeyword(value):
        raise _error(f"{field} must be a non-reserved Python keyword argument name")
    if value.startswith("__") and value.endswith("__"):
        raise _error(f"{field} must not be a reserved dunder argument name")
    # Prefect consumes these in Task.__call__ rather than passing them to the
    # export. In particular return_state=True would hide a failed task result.
    if value in {"return_state", "wait_for"}:
        raise _error(f"{field} uses the reserved Prefect argument {value!r}")
    return value


def _task_key_for_local(task_toml: Path) -> str:
    return f"local:{task_toml.resolve()}"


def _task_key_for_release(root: Path, digest: str) -> str:
    return f"released:{root.resolve()}:{digest}"


def editor_catalog(project: Project | str | Path) -> dict[str, Any]:
    """Return the fresh metadata snapshot plus the task keys executable by it.

    ``bindings`` only contains explicit bindings. Discovered authored tasks are
    intentionally absent until a project author binds them in ``weavem.toml``.
    """
    active = project if isinstance(project, Project) else Project.open(project)
    report = active.inspect()
    tasks = [item for item in report['tasks'] if item['valid']]
    releases = [item for item in report['releases'] if item['valid']]
    metadata = {
        'schema': 1, 'project': report['project'],
        'tasks': [{'path': item['path'], 'metadata': item['metadata'], 'interface': item['interface']} for item in tasks],
        'flows': [{'path': item['path'], 'metadata': item['metadata']} for item in report['flows'] if item['valid']],
        'bindings': [{key: value for key, value in item.items() if key != 'valid'}
                     for item in report['bindings'] if item['valid']],
        'releases': [{key: value for key, value in item.items() if key not in {'valid', 'interface'}} for item in releases],
    }
    bindings: dict[str, str] = {}
    hints: dict[str, Any] = {}
    interfaces: dict[str, Any] = {}
    local = {item['path']: item for item in tasks}
    for item in tasks:
        key = _task_key_for_local(Path(item['path']))
        interfaces[key] = item['interface']
        hint = interface_parameter_hint(item['interface'])
        if hint is None:
            hint = metadata_parameter_hint(tuple(item['metadata']['inputs']))
        elif hint['origin'] == 'source':
            # Missing annotations may retain explicitly advisory legacy widgets.
            legacy = metadata_parameter_hint(tuple(item['metadata']['inputs']))
            by_name = {value['name']: value for value in (legacy or {}).get('parameters', [])}
            for parameter in hint['parameters']:
                if 'annotation' not in parameter and parameter['name'] in by_name:
                    parameter.update({name: value for name, value in by_name[parameter['name']].items()
                                      if name in {'kind', 'annotation'}})
        if hint is not None:
            hints[key] = hint
    release_by_identity = {(item['metadata']['task_id'], item['metadata']['version'], item['manifest_sha256']): item for item in releases}
    for binding in report['bindings']:
        if not binding['valid']:
            continue
        if binding['path'] is not None:
            path = str((Path(binding['path']) / 'task.toml').resolve())
            if path in local:
                bindings[_task_key_for_local(Path(path))] = binding['alias']
            continue
        task_id, version = binding['release'].split('==', 1)
        item = release_by_identity.get((task_id, version, binding['manifest_sha256']))
        if item is None:
            continue
        key = _task_key_for_release(Path(item['root']), item['manifest_sha256'])
        bindings[key] = binding['alias']
        interfaces[key] = item['interface']
        hint = interface_parameter_hint(item['interface'])
        if hint is not None:
            hints[key] = hint
    return {'metadata': metadata, 'bindings': bindings, 'parameterHints': hints,
            'interfaces': interfaces, 'diagnostics': report['diagnostics'], 'complete': report['complete']}


def _mapping(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise _error(f"{field} must be an object")
    return value


def validate_graph(spec: Any, project: Project | str | Path) -> GraphPlan:
    """Validate graph structure and current task pins without importing payloads."""
    root = _mapping(spec, "graph")
    if root.get("kind") != "weavem.graph" or type(root.get("schema")) is not int or root["schema"] not in {1, 2}:
        raise _error("requires kind 'weavem.graph' and schema 1 or 2")
    schema = root["schema"]
    name = root.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > 200:
        raise _error("name must be a non-empty string no longer than 200 characters")
    raw_nodes = root.get("nodes")
    raw_edges = root.get("edges")
    if not isinstance(raw_nodes, list) or not isinstance(raw_edges, list):
        raise _error("nodes and edges must be arrays")
    if not raw_nodes:
        raise _error("requires at least one node")
    if len(raw_nodes) > MAX_NODES or len(raw_edges) > MAX_EDGES:
        raise _error(f"exceeds limits of {MAX_NODES} nodes or {MAX_EDGES} edges")

    catalog = editor_catalog(project)
    aliases: Mapping[str, str] = catalog["bindings"]
    nodes: list[GraphNode] = []
    node_ids: set[str] = set()
    for index, raw in enumerate(raw_nodes):
        item = _mapping(raw, f"nodes[{index}]")
        node_id = item.get("id")
        task_key = item.get("taskKey")
        parameters = item.get("parameters", {})
        if not isinstance(node_id, str) or not node_id or len(node_id) > 200:
            raise _error(f"nodes[{index}].id must be a non-empty string")
        if node_id in node_ids:
            raise _error(f"duplicate node id: {node_id}")
        if not isinstance(task_key, str) or task_key not in aliases:
            raise _error(f"nodes[{index}] selects a task that is not currently bound by the project")
        if not isinstance(parameters, dict) or not _json_value(parameters):
            raise _error(f"nodes[{index}].parameters must be a strict JSON object")
        for argument in parameters:
            _argument(argument, f"nodes[{index}].parameters key")
        node_ids.add(node_id)
        nodes.append(GraphNode(node_id, task_key, dict(parameters)))

    edges: list[GraphEdge] = []
    edge_ids: set[str] = set()
    incoming: dict[str, set[str]] = {node.id: set() for node in nodes}
    for index, raw in enumerate(raw_edges):
        item = _mapping(raw, f"edges[{index}]")
        edge_id, source, target = item.get("id"), item.get("source"), item.get("target")
        if not isinstance(edge_id, str) or not edge_id or edge_id in edge_ids:
            raise _error(f"edges[{index}].id must be unique and non-empty")
        if (not isinstance(source, str) or source not in node_ids
                or not isinstance(target, str) or target not in node_ids):
            raise _error(f"edges[{index}] references an unknown node")
        if source == target:
            raise _error(f"edges[{index}] cannot connect a node to itself")
        argument = _argument(item.get("argument"), f"edges[{index}].argument")
        raw_path = item.get("sourcePath", [])
        if not isinstance(raw_path, list) or any(
                not isinstance(part, str) and (type(part) is not int or part < 0) for part in raw_path):
            raise _error(f"edges[{index}].sourcePath must be an array of string keys or non-negative indexes")
        if raw_path and schema < 2:
            raise _error(f"edges[{index}].sourcePath requires schema 2")
        source_path = tuple(raw_path)
        if argument in incoming[target]:
            raise _error(f"multiple edges assign {argument!r} on node {target}")
        target_node = next(node for node in nodes if node.id == target)
        if argument in target_node.parameters:
            raise _error(f"edge argument {argument!r} conflicts with literal parameters on node {target}")
        edge_ids.add(edge_id)
        incoming[target].add(argument)
        edges.append(GraphEdge(edge_id, source, target, argument, source_path))

    # Core composition owns dependencies, call ordering and known argument rules.
    provisional = GraphPlan(name.strip(), tuple(nodes), tuple(edges), (), dict(aliases))
    from .composition import CompositionError, validate_composition
    try:
        composition = graph_composition(provisional)
        interfaces = {alias: catalog['interfaces'][key] for key, alias in aliases.items() if key in catalog['interfaces']}
        core_plan = validate_composition(composition, aliases=aliases.values())
        validate_composition(core_plan, aliases=aliases.values(), interfaces=interfaces)
    except CompositionError as exc:
        raise _error(str(exc)) from exc
    order = core_plan.order

    # Validate all released artifact pins before code import/invocation. Local
    # bindings intentionally only validate their metadata/path at this stage.
    config = _project_config(project)
    known = read_bindings(config)
    for task_key in sorted(set(node.task_key for node in nodes)):
        alias = aliases[task_key]
        binding = known[alias]
        if binding.release is None:
            continue
        task_id, version = binding.release.split("==", 1)
        ref = binding_store(config, binding).resolve(task_id, version)
        digest = manifest_digest(ref.manifest_path)
        if task_key != _task_key_for_release(ref.root, digest):
            raise _error(f"released task pin changed for binding {alias}")
        if digest != binding.manifest_sha256:
            raise _error(f"released task pin changed for binding {alias}")
        validate_artifact(ref, requested_task_id=task_id, requested_version=version)

    return GraphPlan(name.strip(), tuple(nodes), tuple(edges), tuple(order), dict(aliases))


def graph_composition(plan: GraphPlan, *, name: str | None = None) -> dict[str, Any]:
    """Project visual IDs/keys onto the public, coordinate-free call contract."""
    selected_name = plan.name if name is None else name
    # Historical draft display labels are not executable flow names. Saved
    # authoring validates its filename/export before calling the core emitter.
    if not selected_name.isidentifier() or keyword.iskeyword(selected_name):
        selected_name = 'weavem_editor'
    arguments = {node.id: {key: {'kind': 'literal', 'value': value}
                           for key, value in node.parameters.items()} for node in plan.nodes}
    outgoing = set()
    for edge in plan.edges:
        arguments[edge.target][edge.argument] = {'kind': 'result', 'step': edge.source, 'path': list(edge.source_path)}
        outgoing.add(edge.source)
    return {'schema': 1, 'name': selected_name,
            'steps': [{'id': node.id, 'task': plan.aliases[node.task_key], 'arguments': arguments[node.id]} for node in plan.nodes],
            'outputs': {identity: {'kind': 'result', 'step': identity}
                        for identity in (plan.order or tuple(node.id for node in plan.nodes)) if identity not in outgoing}}


def _preview(value: Any) -> str:
    try:
        preview = repr(value)
    except BaseException:
        preview = "<unprintable result>"
    return preview[:MAX_PREVIEW]


def _error_text(error: BaseException) -> str:
    try:
        text = f"{type(error).__name__}: {error}"
    except BaseException:
        text = type(error).__name__
    return text[:MAX_PREVIEW]


def execute_graph(spec: Any, project: Project | str | Path,
                  emit: Callable[[dict[str, str]], None]) -> dict[str, Any]:
    """Run a validated graph once using normal Prefect task invocation.

    Results live only in this process so arbitrary Python objects can pass along
    edges; event payloads expose bounded repr previews, never the object itself.
    Raises on preflight or task failure after emitting a terminal run event.
    """
    completed: set[str] = set()
    running: str | None = None
    try:
        plan = validate_graph(spec, project)
        by_id = {node.id: node for node in plan.nodes}
        inputs: dict[str, list[GraphEdge]] = {node.id: [] for node in plan.nodes}
        for edge in plan.edges:
            inputs[edge.target].append(edge)
        config = _project_config(project)
        from . import flow, task

        def run():
            nonlocal running
            results: dict[str, Any] = {}
            for node_id in plan.order:
                node = by_id[node_id]
                arguments = dict(node.parameters)
                for edge in inputs[node_id]:
                    value = results[edge.source]
                    for part in edge.source_path:
                        value = value[part]
                    arguments[edge.argument] = value
                running = node_id
                emit({"type": "node", "nodeId": node_id, "status": "running"})
                try:
                    selected = task(plan.aliases[node.task_key], project=config.root,
                                    persist_result=False, retries=0)
                    result = selected(**arguments)
                except BaseException as exc:
                    emit({"type": "node", "nodeId": node_id, "status": "failed", "error": _error_text(exc)})
                    raise
                results[node_id] = result
                completed.add(node_id)
                emit({"type": "node", "nodeId": node_id, "status": "completed", "preview": _preview(result)})
                running = None
            return results

        # Graph names are user-facing draft labels and may contain filesystem
        # separators or punctuation that Prefect rejects as run names.
        result = flow(name="weavem-editor", persist_result=False, retries=0)(run)()
    except BaseException as exc:
        if 'plan' in locals():
            for node_id in plan.order:
                if node_id not in completed and node_id != running:
                    emit({"type": "node", "nodeId": node_id, "status": "skipped"})
        emit({"type": "run", "status": "failed", "error": _error_text(exc)})
        raise
    emit({"type": "run", "status": "completed"})
    return result
