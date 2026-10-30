"""Validate portable task compositions and emit ordinary Python flow source.

This is an authoring API, not an execution engine.  Unrepresentable Python stays
ordinary source; it is not required to fit this deliberately small model.
"""
from __future__ import annotations

from dataclasses import dataclass
import heapq
import json
import keyword
import math
from typing import Any, Iterable, Mapping

from .contracts import ContractError


class CompositionError(ContractError):
    """A supported composition cannot be translated without guessing."""
    code = "composition.invalid"


def _identifier(value: object, label: str) -> str:
    if (not isinstance(value, str) or not value.isidentifier() or keyword.iskeyword(value)
            or (value.startswith("__") and value.endswith("__"))):
        raise CompositionError(f"{label} must be a non-reserved Python identifier")
    return value


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value or len(value) > 1024:
        raise CompositionError(f"{label} must be non-empty text of at most 1024 characters")
    return value


def _literal(value: object, depth: int = 0) -> Any:
    if depth > 32:
        raise CompositionError("literal nesting exceeds 32 levels")
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    if type(value) is list:
        return [_literal(item, depth + 1) for item in value]
    if type(value) is dict and all(type(key) is str for key in value):
        return {key: _literal(item, depth + 1) for key, item in value.items()}
    raise CompositionError("literals must contain only finite JSON-compatible values")


def _binding(value: object, *, output: bool = False) -> dict[str, Any]:
    if type(value) is not dict:
        raise CompositionError("argument bindings must be explicit literal or result objects")
    if value.get("kind") == "literal" and not output:
        if set(value) != {"kind", "value"}:
            raise CompositionError("literal binding requires only kind and value")
        return {"kind": "literal", "value": _literal(value["value"])}
    if value.get("kind") != "result" or set(value) - {"kind", "step", "path"}:
        raise CompositionError("result binding requires kind, step and optional path")
    step = _text(value.get("step"), "result step")
    path = value.get("path", [])
    if (type(path) is not list or len(path) > 32
            or any(type(item) is not str and not (type(item) is int and item >= 0) for item in path)):
        raise CompositionError("result path must contain string keys or non-negative integer indexes")
    return {"kind": "result", "step": step, "path": list(path)}


def _check_arguments(step: dict[str, Any], interface: Mapping[str, Any] | None) -> None:
    if interface is None:
        return
    from .interfaces import validate_interface
    try:
        interface = validate_interface(interface)
    except ValueError as exc:
        raise CompositionError(f"invalid interface for task {step['task']}: {exc}") from exc
    if interface['complete'] is not True:
        return
    parameters = interface['parameters']
    known = {item["name"]: item for item in parameters}
    has_kwargs = any(item.get("kind") == "var_keyword" for item in parameters)
    supplied = set(step["arguments"])
    for name in supplied:
        parameter = known.get(name)
        if parameter is not None and parameter.get("kind") == "positional_only":
            # Python permits the same name inside **kwargs, but that does not
            # satisfy a required positional argument; stay source-only here.
            raise CompositionError(f"step {step['id']} needs source-only positional argument {name}")
        if not has_kwargs and (parameter is None or parameter.get("kind") == "var_positional"):
            raise CompositionError(f"step {step['id']} has unknown argument {name}")
    for name, parameter in known.items():
        if parameter.get("required") is True and name not in supplied:
            raise CompositionError(f"step {step['id']} is missing required argument {name}")


@dataclass(frozen=True)
class CompositionPlan:
    """Detached validated JSON plus deterministic call order."""
    name: str
    order: tuple[str, ...]
    _json: str

    def to_mapping(self) -> dict[str, Any]:
        return json.loads(self._json)


def validate_composition(value: object, *, aliases: Iterable[str] | None = None,
                         interfaces: Mapping[str, Mapping[str, Any]] | None = None) -> CompositionPlan:
    """Validate schema 1 without importing tasks or executing their annotations.

    ``interfaces`` may reject known calling-convention violations, never infer
    runtime type compatibility.  Unknown interfaces impose no invented limits.
    """
    if isinstance(value, CompositionPlan):
        value = value.to_mapping()
    if type(value) is not dict or set(value) != {"schema", "name", "steps", "outputs"}:
        raise CompositionError("composition requires schema, name, steps and outputs")
    if type(value["schema"]) is not int or value["schema"] != 1:
        raise CompositionError("unsupported composition schema")
    name = _identifier(value["name"], "flow name")
    if type(value["steps"]) is not list or len(value["steps"]) > 10000:
        raise CompositionError("steps must be an array of at most 10000 calls")
    allowed = None if aliases is None else set(aliases)
    steps = []
    identities: dict[str, int] = {}
    for raw in value["steps"]:
        if type(raw) is not dict or set(raw) != {"id", "task", "arguments"}:
            raise CompositionError("each step requires id, task and arguments")
        identity = _text(raw["id"], "step id")
        if identity in identities:
            raise CompositionError(f"duplicate step id: {identity}")
        alias = _text(raw["task"], "task alias")
        if allowed is not None and alias not in allowed:
            raise CompositionError(f"undefined task alias: {alias}")
        if type(raw["arguments"]) is not dict:
            raise CompositionError("step arguments must be a named mapping")
        arguments = {_identifier(argument, "argument name"): _binding(binding)
                     for argument, binding in raw["arguments"].items()}
        step = {"id": identity, "task": alias, "arguments": arguments}
        if interfaces is not None:
            _check_arguments(step, interfaces.get(alias))
        identities[identity] = len(steps)
        steps.append(step)
    if type(value["outputs"]) is not dict:
        raise CompositionError("outputs must be an explicitly named result mapping")
    outputs = {_text(key, "output name"): _binding(binding, output=True)
               for key, binding in value["outputs"].items()}
    dependencies: dict[str, set[str]] = {}
    children: dict[str, list[str]] = {identity: [] for identity in identities}
    for step in steps:
        parents = {binding["step"] for binding in step["arguments"].values()
                   if binding["kind"] == "result"}
        missing = parents - identities.keys()
        if missing:
            raise CompositionError(f"step {step['id']} references missing step {sorted(missing)[0]}")
        dependencies[step["id"]] = parents
        for parent in parents:
            children[parent].append(step["id"])
    for binding in outputs.values():
        if binding["step"] not in identities:
            raise CompositionError(f"output references missing step {binding['step']}")
    # Stable Kahn ordering respects explicit source order whenever it already
    # satisfies dependencies. Canvas positions are never part of this model.
    ready = [(identities[identity], identity) for identity, parents in dependencies.items() if not parents]
    heapq.heapify(ready)
    remaining = {identity: len(parents) for identity, parents in dependencies.items()}
    order = []
    while ready:
        _, identity = heapq.heappop(ready)
        order.append(identity)
        for child in children[identity]:
            remaining[child] -= 1
            if remaining[child] == 0:
                heapq.heappush(ready, (identities[child], child))
    if len(order) != len(steps):
        raise CompositionError("composition contains a dependency cycle")
    normalized = {"schema": 1, "name": name, "steps": steps, "outputs": outputs}
    return CompositionPlan(name, tuple(order), json.dumps(normalized, ensure_ascii=True, allow_nan=False))


def emit_flow(value: object, *, export: str | None = None,
              aliases: Iterable[str] | None = None,
              interfaces: Mapping[str, Mapping[str, Any]] | None = None) -> str:
    """Emit deterministic ordinary Python; no graph interpretation at runtime."""
    plan = validate_composition(value, aliases=aliases, interfaces=interfaces)
    export = _identifier(plan.name if export is None else export, "flow export")
    data = plan.to_mapping()
    steps = {step["id"]: step for step in data["steps"]}
    variables = {identity: f"_weavem_step_{index + 1}" for index, identity in enumerate(plan.order)}
    task_aliases = list(dict.fromkeys(steps[identity]["task"] for identity in plan.order))
    task_variables = {}
    index = 1
    for alias in task_aliases:
        while f"_weavem_task_{index}" == export:
            index += 1
        task_variables[alias] = f"_weavem_task_{index}"
        index += 1
    lines = ["from weavem import flow, task", ""]
    lines.extend(f"{task_variables[alias]} = task({alias!r})" for alias in task_aliases)
    lines.extend(["", "", "@flow", f"def {export}():"])

    def expression(binding):
        if binding["kind"] == "literal":
            return repr(binding["value"])
        return variables[binding["step"]] + "".join(f"[{part!r}]" for part in binding["path"])

    for identity in plan.order:
        step = steps[identity]
        arguments = ", ".join(f"{name}={expression(binding)}" for name, binding in step["arguments"].items())
        lines.append(f"    # weavem-step: {json.dumps(identity, ensure_ascii=True)}")
        lines.append(f"    {variables[identity]} = {task_variables[step['task']]}({arguments})")
    outputs = ", ".join(f"{name!r}: {expression(binding)}" for name, binding in data["outputs"].items())
    lines.extend([f"    return {{{outputs}}}", ""])
    return "\n".join(lines)
