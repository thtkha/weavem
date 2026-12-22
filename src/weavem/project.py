"""Read-only project discovery shared by strict metadata and resilient inspection."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import tomllib

from .bindings import TaskBinding, binding_store, parse_binding
from .config import resolve_project
from .contracts import ContractError, Manifest, SourceSpec, StoreError
from .diagnostics import Diagnostic
from .flow_contracts import FlowSpec
from .flow_sources import flow_candidates


def _regular(path: Path) -> None:
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ContractError(f"symlinked metadata/source path is not allowed: {path}")
    if not path.is_file():
        raise ContractError(f"missing metadata/source file: {path}")


def _source(definition: Path, relative: str) -> None:
    path = definition.parent / relative
    _regular(path)
    if not path.resolve().is_relative_to(definition.parent.resolve()):
        raise ContractError(f"source escapes definition directory: {path}")


def _task_files(root: Path, excluded: tuple[Path, ...]):
    if root.is_symlink() or not root.exists():
        return
    # A project may itself live inside a global work directory (e.g. CI).
    # Prune configured artifact subtrees, not ancestors of the discovery root.
    excluded = tuple(path for path in excluded if path.is_relative_to(root.resolve()))
    def failed(error):
        raise error
    for directory, children, files in os.walk(root, followlinks=False, onerror=failed):
        parent = Path(directory)
        if any(parent.resolve().is_relative_to(path) for path in excluded):
            children[:] = []
            continue
        children[:] = sorted(name for name in children
                             if not name.startswith('.')
                             and not (parent / name).is_symlink())
        if 'task.toml' in files:
            yield parent / 'task.toml'


def _binding_metadata(binding: TaskBinding) -> dict:
    return {'alias': binding.alias, 'path': str(binding.path) if binding.path else None,
            'release': binding.release, 'source': binding.source,
            'manifest_sha256': binding.manifest_sha256}


class Project:
    """A local project handle; every inspection rereads current definitions."""

    def __init__(self, root: Path, config_path: Path | None):
        self._target = config_path if config_path is not None else root

    @classmethod
    def open(cls, path: str | Path | None = None) -> Project:
        """Select a directory/config file, or discover from cwd when omitted."""
        config = resolve_project(path)
        return cls(config.root, config.config_path)

    def metadata(self) -> dict:
        """Return the existing strict schema-1 metadata snapshot.

        No payload code is imported and no payload compatibility/integrity check
        is performed. Inspect a stable checkout: this is not a filesystem transaction.
        """
        try:
            return self._metadata()
        except (OSError, ValueError) as exc:
            raise ContractError(f"cannot inspect project {self._target}: {exc}") from exc

    def inspect(self) -> dict:
        """Return schema-1 records and item diagnostics without importing payloads.

        ``complete`` is false when individual definitions cannot be inspected.
        Invalid project configuration preventing trustworthy resolution still raises
        ContractError. This read-only report does not validate executable payloads.
        """
        try:
            return self._scan(strict=False)
        except (OSError, ValueError) as exc:
            raise ContractError(f"cannot inspect project {self._target}: {exc}") from exc

    def _metadata(self) -> dict:
        report = self._scan(strict=True)
        return {
            'schema': 1, 'project': {key: value for key, value in report['project'].items() if key != 'flow_paths'},
            'tasks': [{'path': item['path'], 'metadata': item['metadata']} for item in report['tasks']],
            'flows': [{'path': item['path'], 'metadata': item['metadata']} for item in report['flows']],
            'bindings': [{key: value for key, value in item.items() if key != 'valid'}
                         for item in report['bindings']],
            'releases': [{key: value for key, value in item.items() if key not in {'valid', 'interface'}}
                         for item in report['releases']],
        }

    def _scan(self, *, strict: bool) -> dict:
        config = resolve_project(self._target)
        raw = {}
        if config.config_path is not None:
            _regular(config.config_path)
            raw = tomllib.loads(config.config_path.read_text(encoding='utf-8'))
        diagnostics = []

        def problem(code: str, location: str | Path, error: Exception, *, context: str | None = None) -> None:
            message = f'{context}: {error}' if context else str(error)
            if strict:
                raise ContractError(message) from error
            diagnostics.append(Diagnostic(code, message, str(location)).to_mapping())

        # Binding validation is shared with read_bindings; only the error policy differs.
        bindings, binding_records = {}, {}
        raw_bindings = raw.get('tasks', {})
        if not isinstance(raw_bindings, dict):
            problem('binding.invalid', f'{config.config_path}:tasks', ContractError('tasks must be a table'))
            raw_bindings = {}
        for alias, value in sorted(raw_bindings.items()):
            location = f'{config.config_path}:tasks.{alias}'
            try:
                binding = parse_binding(config, alias, value)
            except (OSError, ValueError) as exc:
                binding_records[alias] = {'alias': alias, 'valid': False}
                problem('binding.invalid', location, exc, context=f'task binding {alias}')
            else:
                bindings[alias] = binding
                binding_records[alias] = _binding_metadata(binding) | {'valid': True}

        paths = set()
        try:
            for path in _task_files(config.root / 'tasks',
                                    (config.store_path.resolve(), config.work_dir.resolve())):
                paths.add(path)
        except OSError as exc:
            problem('task.discovery', config.root / 'tasks', exc)
        binding_paths = {}
        for alias, binding in bindings.items():
            if binding.path is not None:
                lexical = config.root / raw_bindings[alias]['path'] / 'task.toml'
                # Normalize safe spellings for deduplication, never a symlink path.
                candidate = (lexical if any(part.is_symlink() for part in (lexical, *lexical.parents))
                             else lexical.resolve())
                binding_paths[alias] = str(candidate.absolute())
                paths.add(candidate)

        tasks, task_validity = [], {}
        for path in sorted(paths):
            item = {'path': str(path.absolute()), 'valid': False, 'metadata': None}
            try:
                _regular(path)
                spec = SourceSpec.from_toml(path)
                item['metadata'] = spec.to_mapping()
                _source(path, spec.source_path)
                if not strict:
                    from .interfaces import source_interface
                    item['interface'] = source_interface((path.parent / spec.source_path).read_bytes(), spec.export)
            except (OSError, ValueError) as exc:
                problem('task.invalid', path, exc, context=f'task definition {path}')
            else:
                item['path'] = str(path.resolve())
                item['valid'] = True
            task_validity[str(path.absolute())] = item['valid']
            tasks.append(item)
        for alias, binding in bindings.items():
            if binding.path is not None and not task_validity.get(binding_paths[alias], False):
                binding_records[alias]['valid'] = False

        releases = {}
        for alias, binding in sorted(bindings.items()):
            if binding.release is None:
                continue
            location = f'{config.config_path}:tasks.{alias}'
            try:
                task_id, version = binding.release.split('==', 1)
                ref = binding_store(config, binding).resolve(task_id, version)
                manifest = Manifest.from_json_bytes(ref.manifest_path.read_bytes())
                digest = hashlib.sha256(manifest.to_json_bytes()).hexdigest()
                if digest != binding.manifest_sha256:
                    raise ContractError('pinned manifest digest mismatch')
                root = str(ref.root.resolve())
            except (OSError, ValueError, StoreError) as exc:
                binding_records[alias]['valid'] = False
                problem('binding.release', location, exc, context=f'task binding {alias}')
            else:
                releases[root] = {'kind': 'task', 'root': root, 'valid': True,
                                  'manifest_sha256': digest, 'metadata': manifest.to_mapping()}
                if not strict:
                    from .interfaces import legacy_interface
                    releases[root]['interface'] = (releases[root]['metadata']['interface'] if manifest.interface is not None
                                                   else legacy_interface(manifest.inputs, manifest.output, manifest.description))

        # Root resolution errors are fatal: inspecting a different root would be misleading.
        candidates = flow_candidates(config, on_error=lambda path, error: problem('flow.discovery', path, error))
        flows = []
        for name, definitions in candidates.items():
            for path in definitions:
                item = {'path': str(path.absolute()), 'valid': False, 'metadata': None}
                if len(definitions) != 1:
                    error = ContractError(f'ambiguous local flow {name}: ' + ' and '.join(map(str, definitions)))
                    problem('flow.ambiguous', path, error)
                    flows.append(item)
                    continue
                try:
                    _regular(path)
                    data = tomllib.loads(path.read_text(encoding='utf-8'))
                    spec = FlowSpec.from_mapping(data.get('flow', data))
                    item['metadata'] = spec.to_mapping()
                    _source(path, spec.source)
                    missing = sorted(set(spec.tasks) - bindings.keys())
                    if missing:
                        raise ContractError(f"undefined task aliases: {', '.join(missing)}")
                    invalid = sorted(alias for alias in spec.tasks if not binding_records[alias]['valid'])
                    if invalid:
                        raise ContractError(f"invalid task bindings: {', '.join(invalid)}")
                except (OSError, ValueError) as exc:
                    problem('flow.invalid', path, exc, context=f'flow definition {path}')
                else:
                    item['path'] = str(path.resolve())
                    item['valid'] = True
                flows.append(item)

        return {
            'schema': 1, 'complete': not diagnostics,
            'project': {'root': str(config.root),
                        'config_path': str(config.config_path) if config.config_path else None,
                        'store_path': str(config.store_path), 'work_dir': str(config.work_dir),
                        'flow_paths': [str(path) for path in (config.flow_paths or (config.root / 'flows',))]},
            'tasks': tasks, 'flows': flows,
            'bindings': [binding_records[key] for key in sorted(binding_records)],
            'releases': [releases[key] for key in sorted(releases)],
            'diagnostics': diagnostics,
        }
