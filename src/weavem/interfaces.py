"""Data-only callable descriptions, extracted without importing authored code.

These describe declarations, not runtime type guarantees. Dynamic exports and
values remain explicitly unknown; consumers must not turn hints into coercions.
"""
from __future__ import annotations

import ast
import json
import keyword
import math
from typing import Any, Mapping

INTERFACE_SCHEMA_VERSION = 1
_MAX_SOURCE = 1024 * 1024
_MAX_TEXT = 4096
_MAX_PARAMETERS = 256
_MAX_SHAPE_DEPTH = 4
_KINDS = {'positional_only', 'positional_or_keyword', 'var_positional', 'keyword_only', 'var_keyword'}


def _json_value(value: object, depth: int = 0) -> bool:
    if depth > 32:
        return False
    if value is None or type(value) in (str, bool, int):
        return True
    if type(value) is float:
        return math.isfinite(value)
    if type(value) in (list, tuple):
        return all(_json_value(item, depth + 1) for item in value)
    if isinstance(value, Mapping):
        return all(type(key) is str and _json_value(item, depth + 1) for key, item in value.items())
    return False


def _copy(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _copy(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_copy(item) for item in value]
    return value


def _literal_value(value: object) -> bool:
    """Unlike frozen metadata arrays, authored tuples are not JSON defaults."""
    if type(value) in (tuple, set):
        return False
    if type(value) is list:
        return all(_literal_value(item) for item in value)
    if type(value) is dict:
        return all(type(key) is str and _literal_value(item) for key, item in value.items())
    return _json_value(value)


def _text(value: object, *, nullable: bool = False) -> None:
    if nullable and value is None:
        return
    if not isinstance(value, str) or len(value) > _MAX_TEXT:
        raise ValueError('interface text must be a bounded string')


def _identifier(value: object) -> None:
    if not isinstance(value, str) or not value.isidentifier() or keyword.iskeyword(value):
        raise ValueError('interface parameter/field name must be a Python identifier')


def _shape(value: object, depth: int = 0) -> None:
    if not isinstance(value, Mapping) or depth >= _MAX_SHAPE_DEPTH or value.get('advisory') is not True:
        raise ValueError('interface shapes must be bounded advisory descriptions')
    if value.get('kind') == 'literal':
        if set(value) != {'kind', 'advisory', 'values'}:
            raise ValueError('invalid literal interface shape')
        if not isinstance(value['values'], (list, tuple)) or not value['values'] or not _json_value(value['values']):
            raise ValueError('literal interface shape needs JSON-compatible choices')
    elif value.get('kind') == 'typed_dict':
        if set(value) != {'kind', 'advisory', 'fields'} or not isinstance(value['fields'], (list, tuple)):
            raise ValueError('invalid TypedDict interface shape')
        if len(value['fields']) > _MAX_PARAMETERS:
            raise ValueError('too many interface fields')
        names = set()
        for item in value['fields']:
            if not isinstance(item, Mapping) or set(item) - {'name', 'required', 'annotation', 'shape'} or not {'name', 'required', 'annotation'} <= set(item):
                raise ValueError('invalid interface field')
            _identifier(item['name'])
            if item['name'] in names or type(item['required']) is not bool:
                raise ValueError('duplicate or invalid interface field')
            names.add(item['name'])
            _text(item['annotation'], nullable=True)
            if 'shape' in item:
                _shape(item['shape'], depth + 1)
    else:
        raise ValueError('unsupported interface shape')


def validate_interface(value: object) -> dict[str, Any]:
    """Validate a versioned declaration and return an independent JSON copy."""
    fields = {'schema', 'origin', 'complete', 'parameters', 'returns', 'description', 'limitations'}
    if not isinstance(value, Mapping) or set(value) - (fields | {'legacy'}) or not fields <= set(value):
        raise ValueError('invalid callable interface fields')
    if type(value['schema']) is not int or value['schema'] != INTERFACE_SCHEMA_VERSION:
        raise ValueError('unsupported callable interface schema')
    if not isinstance(value['origin'], str) or value['origin'] not in {'source', 'legacy'} or type(value['complete']) is not bool:
        raise ValueError('invalid callable interface provenance')
    if value['origin'] == 'legacy':
        legacy = value.get('legacy')
        if value['complete'] or not isinstance(legacy, Mapping) or set(legacy) != {'inputs', 'output'}:
            raise ValueError('legacy descriptions cannot claim a complete callable interface')
        if not isinstance(legacy['inputs'], (list, tuple)):
            raise ValueError('legacy inputs must be descriptions')
        for item in legacy['inputs']:
            _text(item)
        _text(legacy['output'])
    elif 'legacy' in value:
        raise ValueError('source interface cannot contain legacy descriptions')
    _text(value['description'], nullable=True)
    if not isinstance(value['limitations'], (list, tuple)) or len(value['limitations']) > _MAX_PARAMETERS:
        raise ValueError('invalid interface limitations')
    for limitation in value['limitations']:
        _text(limitation)
    parameters = value['parameters']
    if not isinstance(parameters, (list, tuple)) or len(parameters) > _MAX_PARAMETERS:
        raise ValueError('invalid interface parameters')
    names = set()
    variadics = set()
    previous_kind = -1
    positional_default_seen = False
    ranks = {'positional_only': 0, 'positional_or_keyword': 1, 'var_positional': 2, 'keyword_only': 3, 'var_keyword': 4}
    for item in parameters:
        required = {'name', 'kind', 'required', 'has_default', 'default_known', 'annotation'}
        if not isinstance(item, Mapping) or not required <= set(item) or set(item) - (required | {'default', 'shape'}):
            raise ValueError('invalid interface parameter fields')
        _identifier(item['name'])
        if item['name'] in names or not isinstance(item['kind'], str) or item['kind'] not in _KINDS:
            raise ValueError('duplicate parameter or unsupported parameter kind')
        names.add(item['name'])
        if any(type(item[key]) is not bool for key in ('required', 'has_default', 'default_known')):
            raise ValueError('interface parameter flags must be booleans')
        variadic = item['kind'] in {'var_positional', 'var_keyword'}
        if ranks[item['kind']] < previous_kind or (variadic and item['kind'] in variadics):
            raise ValueError('invalid Python parameter ordering')
        previous_kind = ranks[item['kind']]
        if variadic:
            variadics.add(item['kind'])
        if item['kind'] in {'positional_only', 'positional_or_keyword'}:
            if positional_default_seen and not item['has_default']:
                raise ValueError('required positional parameter follows a default')
            positional_default_seen = positional_default_seen or item['has_default']
        if item['required'] != (not item['has_default'] and not variadic) or (variadic and item['has_default']):
            raise ValueError('inconsistent interface parameter requiredness')
        if item['default_known'] != ('default' in item) or (item['default_known'] and not item['has_default']):
            raise ValueError('inconsistent interface default knowledge')
        if 'default' in item and not _json_value(item['default']):
            raise ValueError('known interface defaults must be JSON-compatible')
        _text(item['annotation'], nullable=True)
        if 'shape' in item:
            _shape(item['shape'])
    returns = value['returns']
    if not isinstance(returns, Mapping) or not {'annotation'} <= set(returns) or set(returns) - {'annotation', 'shape'}:
        raise ValueError('invalid interface return description')
    _text(returns['annotation'], nullable=True)
    if 'shape' in returns:
        _shape(returns['shape'])
    if value['origin'] == 'legacy' and parameters:
        raise ValueError('legacy descriptions cannot invent callable parameters')
    if not _json_value(value):
        raise ValueError('interface must contain only JSON-compatible values')
    return _copy(value)


def _unknown(reason: str) -> dict[str, Any]:
    return {'schema': 1, 'origin': 'source', 'complete': False, 'parameters': [],
            'returns': {'annotation': None}, 'description': None, 'limitations': [reason]}


def legacy_interface(inputs=(), output='Any', description=None) -> dict[str, Any]:
    """Preserve descriptive legacy metadata without inventing a signature."""
    limitations = ['legacy_descriptions_only']

    def bounded(value):
        # Schema 1 allowed arbitrary prose. Only its advisory view is bounded.
        if isinstance(value, str) and len(value) > _MAX_TEXT:
            if 'legacy_text_truncated' not in limitations:
                limitations.append('legacy_text_truncated')
            return value[:_MAX_TEXT]
        return value

    return validate_interface({'schema': 1, 'origin': 'legacy', 'complete': False,
                               'parameters': [], 'returns': {'annotation': None},
                               'description': bounded(description), 'limitations': limitations,
                               'legacy': {'inputs': [bounded(item) for item in inputs], 'output': bounded(output)}})


def _annotation(node: ast.expr | None) -> str | None:
    try:
        text = ast.unparse(node) if node is not None else None
        return text if text is None or len(text) <= _MAX_TEXT else None
    except (ValueError, RecursionError):
        return None


def _binds(node: ast.AST, name: str, depth: int = 0) -> bool:
    """Conservatively find module bindings without entering nested scopes."""
    if depth > 256:
        raise ValueError('module binding analysis exceeded its depth limit')
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return node.name == name
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return any((item.asname or item.name.split('.')[0]) == name for item in node.names)
    if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
        return node.id == name
    if isinstance(node, ast.Attribute) and isinstance(node.ctx, (ast.Store, ast.Del)):
        return isinstance(node.value, ast.Name) and node.value.id == name
    return any(_binds(child, name, depth + 1) for child in ast.iter_child_nodes(node))


def _typing_names(tree: ast.Module) -> dict[str, str]:
    aliases = {}
    for statement in tree.body:
        if isinstance(statement, ast.Import):
            for item in statement.names:
                name = item.asname or item.name.split('.')[0]
                if item.name == 'typing':
                    aliases[name] = 'typing'
                else:
                    aliases.pop(name, None)
        elif isinstance(statement, ast.ImportFrom):
            for item in statement.names:
                if item.name != '*':
                    name = item.asname or item.name
                    if statement.module == 'typing':
                        aliases[name] = f'typing.{item.name}'
                    else:
                        aliases.pop(name, None)
    # A same-module rebinding makes even a familiar spelling untrustworthy.
    return {name: target for name, target in aliases.items()
            if not any(_binds(item, name) for item in tree.body
                       if not isinstance(item, (ast.Import, ast.ImportFrom)))}


def _typing_name(node: ast.AST, aliases: dict[str, str]) -> str | None:
    if isinstance(node, ast.Name):
        return aliases.get(node.id)
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and aliases.get(node.value.id) == 'typing':
        return f'typing.{node.attr}'
    return None


def _declarations(tree: ast.Module, aliases: dict[str, str]) -> dict[str, ast.ClassDef]:
    result = {}
    for item in tree.body:
        if isinstance(item, ast.ClassDef) and any(_typing_name(base, aliases) == 'typing.TypedDict' for base in item.bases):
            if not any(other is not item and _binds(other, item.name) for other in tree.body):
                result[item.name] = item
    return result


def _declared_shape(node: ast.expr | None, aliases: dict[str, str], typed: dict[str, ast.ClassDef],
                    ancestors: tuple[str, ...] = ()) -> dict[str, Any] | None:
    if len(ancestors) >= _MAX_SHAPE_DEPTH:
        return None
    if isinstance(node, ast.Subscript) and _typing_name(node.value, aliases) == 'typing.Literal':
        values = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
        try:
            choices = [ast.literal_eval(value) for value in values]
        except (ValueError, TypeError, MemoryError, RecursionError):
            return None
        if choices and _literal_value(choices):
            return {'kind': 'literal', 'advisory': True, 'values': choices}
    if isinstance(node, ast.Name) and node.id in typed and node.id not in ancestors:
        definition = typed[node.id]
        total = True
        for option in definition.keywords:
            if option.arg == 'total':
                if not isinstance(option.value, ast.Constant) or type(option.value.value) is not bool:
                    return None
                total = option.value.value
        fields = []
        for item in definition.body:
            if not isinstance(item, ast.AnnAssign) or not isinstance(item.target, ast.Name):
                continue
            annotation, required = item.annotation, total
            if isinstance(annotation, ast.Subscript):
                wrapper = _typing_name(annotation.value, aliases)
                if wrapper in {'typing.Required', 'typing.NotRequired'}:
                    required = wrapper == 'typing.Required'
                    annotation = annotation.slice
            field = {'name': item.target.id, 'required': required, 'annotation': _annotation(annotation)}
            nested = _declared_shape(annotation, aliases, typed, ancestors + (node.id,))
            if nested is not None:
                field['shape'] = nested
            fields.append(field)
            if len(fields) > _MAX_PARAMETERS:
                return None
        return {'kind': 'typed_dict', 'advisory': True, 'fields': fields}
    return None


def source_interface(source: str | bytes, export: str = 'run') -> dict[str, Any]:
    """Describe an unambiguous plain function declaration without running it.

    This is intentionally not a general Python interpreter: decorators,
    rebinding and factories can change signatures and are reported incomplete.
    """
    if not isinstance(source, (str, bytes)):
        raise ValueError('source must be text or bytes')
    if isinstance(export, str) and keyword.iskeyword(export):
        # A dynamically populated module dictionary can export a Python keyword.
        return _unknown('dynamic_export')
    _identifier(export)
    if len(source) > _MAX_SOURCE:
        return _unknown('source_too_large')
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, UnicodeDecodeError, RecursionError):
        return _unknown('source_syntax_error')
    try:
        result = _describe_function(tree, export)
        # Valid Python literals can exceed the interpreter's JSON integer limit.
        json.dumps(result, allow_nan=False)
        return result
    except (ValueError, RecursionError, OverflowError):
        # Extraction is advisory. Persisted manifests still use strict validation.
        return _unknown('source_analysis_limit')


def _describe_function(tree: ast.Module, export: str) -> dict[str, Any]:
    matches = [item for item in tree.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == export]
    if len(matches) != 1:
        return _unknown('export_not_unambiguous_function')
    function = matches[0]
    if function.decorator_list:
        return _unknown('decorated_export')
    if any(item is not function and _binds(item, export) for item in tree.body):
        return _unknown('rebound_export')
    args = function.args
    aliases = _typing_names(tree)
    typed = _declarations(tree, aliases)
    positional = [*args.posonlyargs, *args.args]
    defaults = [None] * (len(positional) - len(args.defaults)) + list(args.defaults)
    declarations = [(argument, 'positional_only' if index < len(args.posonlyargs) else 'positional_or_keyword', default)
                    for index, (argument, default) in enumerate(zip(positional, defaults))]
    if args.vararg is not None:
        declarations.append((args.vararg, 'var_positional', None))
    declarations.extend((argument, 'keyword_only', default) for argument, default in zip(args.kwonlyargs, args.kw_defaults))
    if args.kwarg is not None:
        declarations.append((args.kwarg, 'var_keyword', None))
    if len(declarations) > _MAX_PARAMETERS:
        return _unknown('too_many_parameters')
    parameters = []
    limitations = []
    for argument, kind, default in declarations:
        item = {'name': argument.arg, 'kind': kind, 'required': default is None and kind not in {'var_positional', 'var_keyword'},
                'has_default': default is not None, 'default_known': False, 'annotation': _annotation(argument.annotation)}
        if argument.annotation is not None and item['annotation'] is None:
            limitations.append(f'annotation_unavailable:{argument.arg}')
        if default is not None:
            try:
                value = ast.literal_eval(default)
                # Tuples/sets are valid Python defaults but not JSON values.
                if _literal_value(value):
                    item.update(default_known=True, default=value)
            except (ValueError, TypeError, MemoryError, RecursionError):
                pass
        shape = _declared_shape(argument.annotation, aliases, typed)
        if shape is not None:
            item['shape'] = shape
        parameters.append(item)
    returns = {'annotation': _annotation(function.returns)}
    if function.returns is not None and returns['annotation'] is None:
        limitations.append('return_annotation_unavailable')
    shape = _declared_shape(function.returns, aliases, typed)
    if shape is not None:
        returns['shape'] = shape
    description = ast.get_docstring(function)
    return validate_interface({'schema': 1, 'origin': 'source', 'complete': True,
                               'parameters': parameters, 'returns': returns,
                               'description': description[:_MAX_TEXT] if description else None,
                               'limitations': limitations})
