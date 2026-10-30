"""Data-only flow locations shared by inspection, loading and authoring."""
from pathlib import Path
from typing import Callable

from .config import ProjectConfig
from .contracts import ContractError


def flow_directories(config: ProjectConfig) -> tuple[Path, ...]:
    """Return ordered roots; explicitly configured roots replace the default."""
    roots = config.flow_paths or (config.root / 'flows',)
    for root in roots:
        if (any(part.is_symlink() for part in (root, *root.parents))
                or (root.exists() and not root.is_dir())):
            raise ContractError(f'flows must be regular project directories: {root}')
    return roots


def flow_candidates(config: ProjectConfig, *, on_error: Callable[[Path, OSError], None] | None = None) -> dict[str, tuple[Path, ...]]:
    """Discover direct TOML children, retaining ambiguous names for diagnostics."""
    candidates: dict[str, list[Path]] = {}
    for root in flow_directories(config):
        if not root.exists():
            continue
        try:
            paths = sorted(root.iterdir())
        except OSError as exc:
            if on_error is None:
                raise
            on_error(root, exc)
            continue
        for path in paths:
            if path.suffix == '.toml':
                candidates.setdefault(path.stem, []).append(path)
    return {name: tuple(paths) for name, paths in sorted(candidates.items())}


def flow_definitions(config: ProjectConfig) -> dict[str, Path]:
    """Resolve unique flow names, never selecting an arbitrary duplicate."""
    result = {}
    for name, paths in flow_candidates(config).items():
        if len(paths) != 1:
            raise ContractError(f'ambiguous local flow {name}: ' + ' and '.join(map(str, paths)))
        result[name] = paths[0]
    return result


def flow_metadata_path(config: ProjectConfig, name: str) -> Path:
    """Resolve an existing definition or the first configured creation root."""
    paths = flow_candidates(config).get(name, ())
    if len(paths) > 1:
        raise ContractError(f'ambiguous local flow {name}: ' + ' and '.join(map(str, paths)))
    return paths[0] if paths else flow_directories(config)[0] / f'{name}.toml'
