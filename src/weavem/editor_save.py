"""Write-free editor review and locked application of the reviewed bytes."""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import replace
from difflib import unified_diff
import hmac
import json
from pathlib import Path
import re
import secrets
import tomllib
import tokenize

from . import authoring
from .config import resolve_project
from .editor_flows import (
    FlowConflictError, FlowPersistenceError, _flow_payload, _generated_source, _metadata, _parse_source, _sidecar,
)
from .editor_graph import editor_catalog, graph_composition, validate_graph
from .editor_source_edits import SourceEditError, patch_source
from .flow_sources import flow_candidates, flow_directories, flow_metadata_path


_REVIEW_KEY = secrets.token_bytes(32)
_TASKS_ARRAY = re.compile(rb"""(?m)^[ \t]*(?:tasks|"tasks"|'tasks')[ \t]*=[ \t]*\[""")


def _json(value, *, sort_keys=False):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False,
                      sort_keys=sort_keys).encode("ascii")


def _patch_metadata(document, aliases):
    raw = document.metadata.encode("utf-8")
    if not aliases:
        return raw
    assignments = list(_TASKS_ARRAY.finditer(raw))
    if len(assignments) != 1:
        raise SourceEditError("the TOML task list cannot be extended unambiguously")
    position = assignments[0].end()
    following = re.match(rb"[ \t]*(?:#[^\r\n]*)?(\r\n|\n|\r)([ \t]*)", raw[position:])
    items = ", ".join(json.dumps(alias, ensure_ascii=False) for alias in aliases).encode("utf-8")
    if following:
        newline, indent = following.groups()
        position += following.end()
        candidate = raw[:position] + items + b"," + newline + indent + raw[position:]
    else:
        candidate = raw[:position] + items + b", " + raw[position:]
    expected = replace(document.spec, tasks=tuple(aliases) + document.spec.tasks)
    if _sidecar(candidate) != expected:
        raise SourceEditError("the updated TOML would alter unrelated flow metadata")
    return candidate


def _same_graph(plan, actual):
    before, after = graph_composition(plan), graph_composition(actual)
    prior = {step["id"]: step for step in before["steps"]}
    return (actual.order == plan.order and set(actual.edges) == set(plan.edges)
            and all(step["task"] == prior[step["id"]]["task"]
                    and step["arguments"].keys() == prior[step["id"]]["arguments"].keys()
                    and all(_json(value) == _json(prior[step["id"]]["arguments"][key])
                            for key, value in step["arguments"].items())
                    for step in after["steps"]))


def _verify_graph(source, metadata, plan, config, catalog):
    spec = _sidecar(metadata)
    compile(source, spec.source, "exec", dont_inherit=True)
    reopened = _parse_source(source, spec, catalog)
    reopened["name"] = plan.name
    if not _same_graph(plan, validate_graph(reopened, config.root)):
        raise SourceEditError("the proposed Python does not reconstruct the requested graph")


def _same_source(path, target, resolved_target, target_stat):
    if path == target:
        return True
    try:
        if path.resolve() == resolved_target:
            return True
        if target_stat is None:
            return False
        stat = path.stat()
    except FileNotFoundError:
        return False
    return (stat.st_dev, stat.st_ino) == (target_stat.st_dev, target_stat.st_ino)


def _affected(config, source_path, metadata_path):
    resolved = source_path.resolve()
    target_stat = source_path.stat() if authoring._regular(source_path) else None
    definitions = [(metadata_path.stem, metadata_path)]
    unknown = []
    safe_roots = (config.root, *flow_directories(config))
    for name, candidates in flow_candidates(config).items():
        for sidecar in candidates:
            if sidecar in {metadata_path, config.config_path}:
                continue
            try:
                physical = sidecar.resolve()
                if not any(physical.is_relative_to(root) for root in safe_roots):
                    raise ValueError("sidecar points outside the project and configured flow roots")
                data = tomllib.loads(authoring._read(physical).decode("utf-8"))
                flow = data.get("flow", data)
                leaf = flow.get("source") if isinstance(flow, dict) else None
                if not isinstance(leaf, str) or Path(leaf).name != leaf or not leaf.endswith(".py"):
                    raise ValueError("no valid source filename")
                paths = {sidecar.parent / leaf, physical.parent / leaf}
                if any(_same_source(path, source_path, resolved, target_stat) for path in paths):
                    definitions.append((name, sidecar))
            except (OSError, ValueError, RuntimeError):
                unknown.append(_display_path(config, sidecar))
    return sorted(definitions), unknown


def _display_path(config, path):
    return (path.relative_to(config.root) if path.is_relative_to(config.root) else path).as_posix()


def _pending(config, metadata_path, source_path, *, own_journal=False):
    """Block review on unresolved transactions without triggering recovery."""
    for root in flow_directories(config):
        for journal in root.glob(".weavem-authoring-*.journal"):
            if own_journal and journal == authoring._journal(metadata_path):
                continue
            name = journal.name.removeprefix(".weavem-authoring-").removesuffix(".journal")
            sidecar = root / f"{name}.toml"
            paths, _, _ = authoring._read_transaction(sidecar)
            stat = source_path.stat() if source_path.exists() else None
            if sidecar == metadata_path or _same_source(paths[0], source_path, source_path.resolve(), stat):
                raise FlowConflictError("pending flow transaction; reopen the flow before saving")
        for journal in root.glob(".weavem-editor-*.journal"):
            if journal.name == f".weavem-editor-{metadata_path.stem}.journal" and root == metadata_path.parent:
                raise FlowPersistenceError("legacy editor recovery journal found; recover using the previous prototype before editing")


def _diff(path, old, new):
    def lines(raw):
        # Keep the actual Python/TOML line separators in the review, including CRLF.
        return re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$", (raw or b"").decode("utf-8"))

    return "".join(line if line.endswith(("\n", "\r")) else line + "\n\\ No newline at end of file\n"
                   for line in unified_diff(lines(old), lines(new),
                                            "/dev/null" if old is None else f"a/{path}",
                                            "/dev/null" if new is None else f"b/{path}"))


def _save_locked(name, graph, layout, expected, config, roots, locks, *,
                 review, review_token, require_review):
    try:
        metadata_path = flow_metadata_path(config, name)
    except ValueError as exc:
        if expected is not None:
            raise FlowConflictError(str(exc)) from exc
        raise
    companion = f"{name}.layout.json"
    exists = authoring._regular(metadata_path)
    if not require_review and not review and metadata_path.parent.is_dir():
        legacy = metadata_path.with_name(f".weavem-editor-{name}.journal")
        if legacy.exists() or legacy.is_symlink():
            raise FlowPersistenceError("legacy editor recovery journal found; recover before editing")
        authoring._recover_journal(metadata_path, source_name=None if exists else f"{name}.py")
        exists = authoring._regular(metadata_path)
    try:
        document = authoring._document(name, metadata_path, (companion,)) if exists else None
    except (authoring.AuthoringError, OSError) as exc:
        if expected is not None and require_review:
            raise FlowConflictError(str(exc)) from exc
        raise
    revision = document.revision if document is not None else None
    if revision != expected:
        raise FlowConflictError("flow changed on disk; reload before saving", revision=revision)
    source_path = document.source_path if document is not None else metadata_path.with_name(f"{name}.py")
    _pending(config, metadata_path, source_path)
    paths = [source_path, metadata_path, metadata_path.with_name(companion)]
    before = ([document.source.encode("utf-8"), document.metadata.encode("utf-8"),
               document.companions[companion]] if document is not None else [None, None, None])
    if authoring._snapshot(paths) != before:
        raise FlowConflictError("the selected files changed or already exist; reload before saving", revision=revision)

    try:
        plan = validate_graph(graph, config.root)
        if plan.name != name:
            raise SourceEditError("graph name must match flow name")
        catalog = editor_catalog(config.root)
        current = _flow_payload(document, config.root, catalog) if document is not None else None
        if current is None:
            source = _generated_source(name, graph, plan).encode("utf-8")
            metadata = _metadata(name, [plan.aliases[node.task_key] for node in plan.nodes])
        elif not current["editable"]:
            raise SourceEditError("refusing to overwrite unsupported handwritten Python: " + current["reason"])
        elif _same_graph(plan, validate_graph(current["graph"], config.root)):
            source, metadata = before[:2]
        else:
            source, aliases = patch_source(document, current["graph"], plan)
            metadata = _patch_metadata(document, aliases)
        selected_layout = None if layout is None else _json(layout, sort_keys=True)
        if current is not None and _json(current["layout"], sort_keys=True) == _json(layout, sort_keys=True):
            selected_layout = before[2]
        after = [source, metadata, selected_layout]
        if any(value is not None and len(value) > authoring._MAX_FILE for value in after):
            raise SourceEditError("flow files must each fit within one MiB")
        if before[:2] != after[:2]:
            _verify_graph(source, metadata, plan, config, catalog)
    except (ValueError, SyntaxError, UnicodeError, RecursionError, tokenize.TokenError) as exc:
        raise FlowPersistenceError(str(exc), revision=revision) from exc

    source_change = before[0] != source
    changes_code = before[:2] != after[:2]

    def affected():
        definitions, unknown = _affected(config, source_path, metadata_path)
        names = sorted({flow for flow, _ in definitions})
        locations = sorted(_display_path(config, path) for _, path in definitions)
        if source_change and len(definitions) > 1:
            raise FlowConflictError("source is shared by other flow definitions; save refused",
                                    code="shared_source", revision=revision, affected=names, definitions=locations)
        if source_change and unknown:
            raise FlowPersistenceError("cannot rule out shared source for: " + ", ".join(unknown),
                                       revision=revision, affected=names, definitions=locations)
        return names, locations

    relative_paths = [_display_path(config, path) for path in paths]
    if review:
        try:
            changes = [{"path": path, "diff": _diff(path, old, new)}
                       for path, old, new in zip(relative_paths, before, after) if old != new]
        except UnicodeDecodeError as exc:
            raise FlowPersistenceError("a changed file is not UTF-8 and cannot be reviewed",
                                       revision=revision) from exc
    try:
        names, locations = affected() if source_change else ([name], [_display_path(config, metadata_path)])
    except FlowPersistenceError as exc:
        if review:
            exc.details.update(source=source.decode("utf-8"), changes=changes)
        raise
    fingerprint = _json([str(config.root), relative_paths, revision, graph, layout, locations,
                         [authoring._identity(value) for value in after]])
    token = hmac.digest(_REVIEW_KEY, fingerprint, "sha256").hex()
    if review:
        return {"allowed": True, "reviewToken": token, "source": source.decode("utf-8"), "changes": changes,
                "currentRevision": revision, "affectedFlows": names, "affectedDefinitions": locations}
    if review_token is not None and not hmac.compare_digest(token.encode(), review_token.encode("utf-8")):
        raise FlowConflictError("save review changed; review the current draft again", code="stale_review",
                                revision=revision)
    if require_review and changes_code and review_token is None:
        raise FlowConflictError("review the source and metadata changes before saving", code="review_required",
                                revision=revision)

    if not metadata_path.parent.is_dir():
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        if metadata_path.parent != config.root:
            locks.enter_context(authoring._process_lock(metadata_path.parent))

    def revalidate():
        latest = resolve_project(config.root)
        if flow_directories(latest) != roots or flow_metadata_path(latest, name) != metadata_path:
            raise FlowConflictError("flow location changed during save; reload before saving", revision=revision)
        _pending(latest, metadata_path, source_path, own_journal=True)
        if source_change:
            affected()
        if changes_code:
            if editor_catalog(latest.root)["bindings"] != catalog["bindings"]:
                raise FlowConflictError("task bindings changed during save; review again", code="stale_review",
                                        revision=revision)

    authoring._atomic_write(metadata_path, list(zip(paths, after)), before, before_replace=revalidate)
    written = authoring._document(name, metadata_path, (companion,))
    return _flow_payload(written, config.root, catalog)


def save_candidate(name, graph, layout, expected, project, *, review, review_token, require_review):
    config = resolve_project(project)
    try:
        with ExitStack() as locks:
            # Serialize editor creation even when a configured root does not
            # exist yet. Directory locks also coordinate with shared-core writes.
            roots = flow_directories(config)
            for root in sorted({config.root, *roots}):
                if root.is_dir():
                    locks.enter_context(authoring._process_lock(root))
            config = resolve_project(config.root)
            if flow_directories(config) != roots:
                raise FlowConflictError("flow locations changed while locking; reload before saving")
            return _save_locked(name, graph, layout, expected, config, roots, locks,
                                review=review, review_token=review_token, require_review=require_review)
    except FlowPersistenceError:
        raise
    except authoring.FlowConflictError as exc:
        raise FlowConflictError(str(exc)) from exc
    except authoring.AuthoringError as exc:
        raise FlowPersistenceError(str(exc)) from exc
