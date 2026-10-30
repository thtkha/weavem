"""Presentation-only form hints projected from public callable interfaces.

The core owns source inspection and published interface metadata. Widget kinds,
legacy descriptive suggestions and nullable display hints are advisory UI policy.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .contracts import SourceSpec
from .interfaces import legacy_interface, source_interface, validate_interface

_MAX_SOURCE = 1024 * 1024


def _kind(annotation: str | None) -> str:
    normalized = (annotation or '').replace('typing.', '').replace('builtins.', '').lower()
    if normalized in {'str', 'string'}:
        return 'string'
    if normalized in {'int', 'float', 'number'}:
        return 'number'
    if normalized in {'bool', 'boolean'}:
        return 'boolean'
    return 'json'


def _field(value: dict[str, Any]) -> dict[str, Any]:
    annotation = value.get('annotation')
    result: dict[str, Any] = {'kind': _kind(annotation)}
    for key in ('name', 'required'):
        if key in value:
            result[key] = value[key]
    if annotation:
        result['annotation'] = annotation
        normalized = annotation.replace(' ', '').replace('typing.', '')
        if '|None' in normalized or 'None|' in normalized or normalized.startswith('Optional['):
            result['nullable'] = True
    shape = value.get('shape', {})
    if shape.get('advisory') is True:
        if shape.get('kind') == 'literal':
            result['choices'] = shape['values']
        elif shape.get('kind') == 'typed_dict':
            result['fields'] = [_field(field) for field in shape['fields']]
    return result


def interface_parameter_hint(interface: dict[str, Any]) -> dict[str, Any] | None:
    """Adapt source or manifest declarations to the existing form-hint envelope."""
    descriptor = validate_interface(interface)
    if descriptor['origin'] == 'legacy':
        return metadata_parameter_hint(tuple(descriptor['legacy']['inputs']))
    if not descriptor['complete']:
        return None
    if any(item['kind'] in {'positional_only', 'var_positional', 'var_keyword'} for item in descriptor['parameters']):
        # These signatures remain available through the core interface, but the
        # current named-argument form cannot represent their calling convention.
        return None
    parameters = []
    for parameter in descriptor['parameters']:
        item = _field(parameter)
        item['hasDefault'] = parameter['has_default']
        if parameter['default_known']:
            item['defaultValue'] = parameter['default']
        elif parameter['has_default']:
            item['defaultDisplay'] = '<dynamic default>'
        parameters.append(item)
    result: dict[str, Any] = {'origin': 'source', 'parameters': parameters}
    if descriptor['description']:
        result['description'] = descriptor['description']
    if descriptor['returns']['annotation'] is not None:
        result['output'] = _field(descriptor['returns'])
    return result


def source_parameter_hint(task_toml: Path, spec: SourceSpec, inputs: tuple[str, ...] = ()) -> dict[str, Any] | None:
    """Compatibility helper: core inspection owns parsing, this only projects."""
    source = task_toml.parent / spec.source_path
    try:
        if (source.is_symlink() or not source.is_file() or source.stat().st_size > _MAX_SOURCE
                or not source.resolve().is_relative_to(task_toml.parent.resolve())):
            return None
        hint = interface_parameter_hint(source_interface(source.read_bytes(), spec.export))
    except (OSError, ValueError):
        return None
    if hint is not None:
        metadata = {item['name']: item for item in (metadata_parameter_hint(inputs) or {}).get('parameters', [])}
        for parameter in hint['parameters']:
            if 'annotation' not in parameter and parameter['name'] in metadata:
                parameter.update({key: value for key, value in metadata[parameter['name']].items()
                                  if key in {'kind', 'annotation'}})
    return hint


def metadata_parameter_hint(inputs: tuple[str, ...]) -> dict[str, Any] | None:
    """Legacy text can suggest a widget, never establish a callable contract."""
    descriptor = legacy_interface(inputs)
    parameters = []
    for description in descriptor['legacy']['inputs']:
        name, separator, annotation = description.partition(':')
        name, annotation = name.strip(), annotation.strip().partition('=')[0].strip()
        if not name.isidentifier():
            continue
        parameters.append({'name': name, 'kind': _kind(annotation if separator else None),
                           'required': False, 'hasDefault': False,
                           **({'annotation': annotation} if annotation else {})})
    return {'origin': 'metadata', 'parameters': parameters} if parameters else None
