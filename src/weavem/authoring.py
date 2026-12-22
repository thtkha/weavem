"""Revision-aware persistence of ordinary flow source and metadata.

Optional companions are opaque sibling bytes, not execution or visual state.
Cooperating writers use a directory lock; external editors are protected by
revision and pre-commit byte checks, not a filesystem-wide compare-and-swap.
"""
from __future__ import annotations

import ast
import base64
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import hashlib
import json
import keyword
import os
from pathlib import Path
import re
import tempfile
import tomllib
from types import MappingProxyType
from typing import Mapping

from .config import resolve_project
from .contracts import ContractError
from .flow_contracts import FlowSpec
from .flow_sources import flow_metadata_path

_MAX_FILE = 1024 * 1024
_MAX_COMPANIONS = 8
_MAX_JOURNAL = 16 * 1024 * 1024
_JOURNAL_PREFIX = '.weavem-authoring-'


class AuthoringError(ContractError):
    """A source operation is invalid or could not be completed safely."""
    code = "authoring.invalid"


class FlowConflictError(AuthoringError):
    """Files no longer match the caller's expected revision."""
    code = "authoring.conflict"


@dataclass(frozen=True)
class FlowDocument:
    name: str
    source_path: Path
    metadata_path: Path
    source: str
    metadata: str
    spec: FlowSpec
    revision: str
    companions: Mapping[str, bytes | None]


def _name(value: object) -> str:
    if (not isinstance(value, str) or not value.isidentifier() or keyword.iskeyword(value)
            or (value.startswith('__') and value.endswith('__'))):
        raise AuthoringError('flow name must be a non-reserved Python identifier')
    return value


def _regular(path: Path, *, required: bool = False) -> bool:
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise AuthoringError(f'symlinked flow path is not allowed: {path}')
    if not path.exists():
        if required:
            raise AuthoringError(f'missing flow file: {path.name}')
        return False
    if not path.is_file():
        raise AuthoringError(f'flow path must be a regular file: {path.name}')
    return True


def _read(path: Path, maximum: int = _MAX_FILE) -> bytes:
    _regular(path, required=True)
    if path.stat().st_size > maximum:
        raise AuthoringError(f'flow file is too large: {path.name}')
    value = path.read_bytes()
    if len(value) > maximum:
        raise AuthoringError(f'flow file is too large: {path.name}')
    return value


def _text(value: object, label: str) -> bytes:
    if not isinstance(value, str):
        raise AuthoringError(f'{label} must be UTF-8 text')
    try:
        raw = value.encode('utf-8')
    except UnicodeError as exc:
        raise AuthoringError(f'{label} must be UTF-8 text') from exc
    if len(raw) > _MAX_FILE:
        raise AuthoringError(f'{label} exceeds the one MiB limit')
    return raw


def _spec(raw: bytes) -> FlowSpec:
    try:
        data = tomllib.loads(raw.decode('utf-8'))
        return FlowSpec.from_mapping(data.get('flow', data))
    except (UnicodeError, ValueError, TypeError) as exc:
        raise AuthoringError(f'invalid flow metadata: {exc}') from exc


def _companions(name: str, names, source_name: str) -> tuple[str, ...]:
    if not isinstance(names, (tuple, list)) or len(names) > _MAX_COMPANIONS:
        raise AuthoringError(f'at most {_MAX_COMPANIONS} companion names are allowed')
    if any(not isinstance(item, str) or not item.startswith(name + '.')
           or Path(item).name != item or '/' in item or '\\' in item
           or item.endswith(('.py', '.toml')) or item == source_name for item in names):
        raise AuthoringError('companions must be distinct flow-prefixed opaque sibling filenames')
    if len(set(names)) != len(names):
        raise AuthoringError('duplicate companion names')
    return tuple(sorted(names))


def _revision(paths: list[Path], values: list[bytes | None]) -> str:
    digest = hashlib.sha256(b'weavem-authoring-v1\0')
    for path, value in zip(paths, values):
        encoded = path.name.encode('utf-8')
        digest.update(len(encoded).to_bytes(8, 'big') + encoded)
        digest.update(b'missing' if value is None else b'present')
        if value is not None:
            digest.update(len(value).to_bytes(8, 'big') + value)
    return digest.hexdigest()


@contextmanager
def _process_lock(directory: Path):
    if any(item.is_symlink() for item in (directory, *directory.parents)):
        raise AuthoringError(f'symlinked flow directory is not allowed: {directory}')
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def _fsync_directory(directory: Path) -> None:
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _stage(path: Path, content: bytes) -> Path:
    descriptor, name = tempfile.mkstemp(prefix=f'.{path.name}.', dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, 'wb') as output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return temporary


def _snapshot(paths: list[Path]) -> list[bytes | None]:
    return [_read(path) if _regular(path) else None for path in paths]


def _identity(value: bytes | None) -> str | None:
    return None if value is None else hashlib.sha256(value).hexdigest()


def _journal(metadata_path: Path) -> Path:
    return metadata_path.parent / f'{_JOURNAL_PREFIX}{metadata_path.stem}.journal'


def _read_transaction(metadata_path: Path) -> tuple[list[Path], list[bytes | None], list[str | None]]:
    journal = _journal(metadata_path)
    try:
        data = json.loads(_read(journal, _MAX_JOURNAL))
        if (type(data) is not dict or set(data) != {'schema', 'names', 'old', 'new'}
                or type(data['schema']) is not int or data['schema'] != 1
                or type(data['names']) is not list or not 2 <= len(data['names']) <= 2 + _MAX_COMPANIONS
                or type(data['old']) is not list or type(data['new']) is not list
                or len(data['old']) != len(data['names']) or len(data['new']) != len(data['names'])):
            raise ValueError('unexpected transaction shape')
        source_name, recorded_metadata = data['names'][:2]
        if (not isinstance(source_name, str) or Path(source_name).name != source_name
                or not source_name.endswith('.py') or '\\' in source_name
                or recorded_metadata != metadata_path.name):
            raise ValueError('invalid transaction filenames')
        # FlowSpec validates the source leaf/module name using the same rules as
        # ordinary definitions; no journal may point outside this directory.
        FlowSpec(1, 'recovery', '1', source_name, 'recovery', ())
        companion_names = _companions(metadata_path.stem, data['names'][2:], source_name)
        if list(companion_names) != data['names'][2:]:
            raise ValueError('noncanonical transaction companions')
        old = [None if value is None else base64.b64decode(value, validate=True) for value in data['old']]
        new = data['new']
        if any(value is not None and len(value) > _MAX_FILE for value in old):
            raise ValueError('oversized transaction preimage')
        if any(value is not None and (not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value)) for value in new):
            raise ValueError('invalid transaction identity')
    except (ValueError, TypeError, KeyError) as exc:
        raise AuthoringError('invalid recovery journal; original files preserved') from exc
    return [metadata_path.parent / name for name in data['names']], old, new


def _recover_journal(metadata_path: Path, *, source_name: str | None = None) -> None:
    """Under the directory lock, recover the transaction owning this source.

    Sidecars can share a Python file. Check for overlapping journals before
    changing anything, since their commit order cannot be inferred safely.
    """
    pending = [path for path in metadata_path.parent.iterdir()
               if path.name.startswith(_JOURNAL_PREFIX) and path.name.endswith('.journal')]
    if not pending:
        return
    own = _journal(metadata_path)
    if own not in pending and _regular(metadata_path):
        source_name = _spec(metadata_path.read_bytes()).source

    selected = None
    # The owner's journal identifies the source even during interrupted creation.
    for journal in sorted(pending, key=lambda path: path != own):
        name = _name(journal.name.removeprefix(_JOURNAL_PREFIX).removesuffix('.journal'))
        paths, old, new = _read_transaction(journal.with_name(f'{name}.toml'))
        if journal == own:
            source_name = paths[0].name
        elif paths[0].name != source_name:
            continue
        if selected is not None:
            raise FlowConflictError('multiple pending transactions share a flow source; files preserved')
        selected = journal, paths, old, new
    if selected is None:
        return
    journal, paths, old, new = selected
    current = _snapshot(paths)
    identities = [_identity(value) for value in current]
    if current != old and identities != new:
        if any(value != before and identity != after
               for value, before, identity, after in zip(current, old, identities, new)):
            raise FlowConflictError('foreign edits conflict with pending recovery; files preserved')
        for path, value, existing in zip(paths, old, current):
            if value == existing:
                continue
            if value is None:
                path.unlink(missing_ok=True)
            else:
                temporary = _stage(path, value)
                try:
                    os.replace(temporary, path)
                finally:
                    temporary.unlink(missing_ok=True)
        _fsync_directory(journal.parent)
    journal.unlink()
    _fsync_directory(journal.parent)


def _atomic_write(metadata_path: Path, files: list[tuple[Path, bytes | None]], expected: list[bytes | None],
                  *, before_replace=None) -> None:
    paths = [path for path, _ in files]
    if _snapshot(paths) != expected:
        raise FlowConflictError('flow changed before preparing save')
    if [content for _, content in files] == expected:
        return
    journal = _journal(metadata_path)
    staged: list[tuple[Path, Path | None]] = []
    journal_temporary = None
    journal_written = False
    try:
        for (path, content), previous in zip(files, expected):
            if content == previous:
                continue
            staged.append((path, _stage(path, content) if content is not None else None))
        if _snapshot(paths) != expected:
            raise FlowConflictError('flow changed while preparing save')
        record = {'schema': 1, 'names': [path.name for path in paths],
                  'old': [None if value is None else base64.b64encode(value).decode('ascii') for value in expected],
                  'new': [_identity(content) for _, content in files]}
        journal_temporary = _stage(journal, json.dumps(record, separators=(',', ':')).encode('utf-8'))
        os.replace(journal_temporary, journal)
        journal_written = True
        _fsync_directory(journal.parent)
        try:
            if before_replace is not None:
                before_replace()
            if _snapshot(paths) != expected:
                raise FlowConflictError('flow changed immediately before saving')
        except BaseException:
            journal.unlink()
            journal_written = False
            _fsync_directory(journal.parent)
            raise
        for path, temporary in staged:
            if temporary is None:
                path.unlink(missing_ok=True)
            else:
                os.replace(temporary, path)
        _fsync_directory(journal.parent)
        journal.unlink()
        journal_written = False
        _fsync_directory(journal.parent)
    except BaseException:
        if journal_written:
            try:
                _recover_journal(metadata_path)
            except (OSError, ValueError) as exc:
                raise AuthoringError(f'save interrupted; recovery journal retained: {journal.name}') from exc
        raise
    finally:
        for _, temporary in staged:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        if journal_temporary is not None:
            journal_temporary.unlink(missing_ok=True)


def _document(name: str, metadata_path: Path, companion_names: tuple[str, ...]) -> FlowDocument:
    metadata = _read(metadata_path)
    spec = _spec(metadata)
    source_path = metadata_path.parent / spec.source
    names = _companions(name, companion_names, spec.source)
    paths = [source_path, metadata_path, *(metadata_path.parent / item for item in names)]
    values = _snapshot(paths)
    if values[1] != metadata:
        raise FlowConflictError('metadata changed while reading the flow')
    if values[0] is None:
        raise AuthoringError(f'missing flow source: {source_path.name}')
    try:
        source_text = values[0].decode('utf-8')
        metadata_text = metadata.decode('utf-8')
    except UnicodeError as exc:
        raise AuthoringError('flow source and metadata must be UTF-8 text') from exc
    return FlowDocument(name, source_path, metadata_path, source_text, metadata_text, spec,
                        _revision(paths, values), MappingProxyType(dict(zip(names, values[2:]))))


def read_flow(name: str, project: str | Path | None = None, *,
              companion_names: tuple[str, ...] = ()) -> FlowDocument:
    """Read exact source/metadata and a revision, recovering a pending transaction.

    A normal read creates no files. A previously interrupted authoring transaction
    is recovered under the same lock before returning a consistent document.
    """
    name = _name(name)
    config = resolve_project(project)
    metadata_path = flow_metadata_path(config, name)
    if not metadata_path.parent.is_dir():
        raise AuthoringError(f'missing flow directory: {metadata_path.parent}')
    with _process_lock(metadata_path.parent):
        _recover_journal(metadata_path)
        return _document(name, metadata_path, companion_names)


def write_flow(name: str, source: str, metadata: str, expected_revision: str | None,
               project: str | Path | None = None, *,
               companions: Mapping[str, bytes | None] | None = None) -> FlowDocument:
    """Write ordinary source plus metadata if all selected bytes still match.

    ``expected_revision=None`` creates a definition; it never overwrites one.
    Explicit companion keys select their bytes for both revision and transaction.
    Pass the same companion names when reading a document before editing it.
    """
    name = _name(name)
    source_raw, metadata_raw = _text(source, 'source'), _text(metadata, 'metadata')
    spec = _spec(metadata_raw)
    try:
        ast.parse(source, filename=spec.source)
    except (SyntaxError, ValueError) as exc:
        raise AuthoringError(f'invalid Python source: {exc}') from exc
    if expected_revision is not None and (not isinstance(expected_revision, str)
                                          or not re.fullmatch('[0-9a-f]{64}', expected_revision)):
        raise AuthoringError('expected revision must be a SHA-256 digest or None')
    if companions is None:
        companions = {}
    if not isinstance(companions, Mapping):
        raise AuthoringError('companions must be a filename-to-bytes mapping')
    names = _companions(name, list(companions), spec.source)
    for value in companions.values():
        if value is not None and (not isinstance(value, bytes) or len(value) > _MAX_FILE):
            raise AuthoringError('companions must contain at most one MiB of bytes or None')
    config = resolve_project(project)
    from .bindings import read_bindings
    missing = set(spec.tasks) - read_bindings(config).keys()
    if missing:
        raise AuthoringError('undefined task aliases: ' + ', '.join(sorted(missing)))
    metadata_path = flow_metadata_path(config, name)
    if any(path.is_symlink() for path in (metadata_path.parent, *metadata_path.parent.parents)):
        raise AuthoringError('symlinked flow directory is not allowed')
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    with _process_lock(metadata_path.parent):
        _recover_journal(metadata_path, source_name=spec.source)
        source_path = metadata_path.parent / spec.source
        source_exists, metadata_exists = _regular(source_path), _regular(metadata_path)
        if metadata_exists:
            old_spec = _spec(_read(metadata_path))
            if old_spec.source != spec.source:
                raise AuthoringError('changing a flow source filename requires an explicit move, not a save')
        if source_exists != metadata_exists:
            raise AuthoringError('flow source and metadata must both exist or both be new')
        paths = [source_path, metadata_path, *(metadata_path.parent / item for item in names)]
        before = _snapshot(paths)
        current = _revision(paths, before) if source_exists else None
        if expected_revision != current:
            raise FlowConflictError('flow changed on disk; reload before saving')
        contents = [source_raw, metadata_raw, *(companions[item] for item in names)]
        _atomic_write(metadata_path, list(zip(paths, contents)), before)
        return _document(name, metadata_path, names)
