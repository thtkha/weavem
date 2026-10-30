"""Callable descriptions are data, not imports or runtime type guarantees."""
from __future__ import annotations

import json
import unittest

from weavem.interfaces import legacy_interface, source_interface, validate_interface


class SourceInterfaceTests(unittest.TestCase):
    def test_plain_signature_preserves_parameter_kinds_and_defaults(self):
        source = '''
raise RuntimeError("inspection must not execute me")
def run(first: str, /, text: str, limit: int = 100, nothing=None,
        dynamic=make_default(), *extras: int, enabled: bool = True, **options) -> str:
    """Summarize a document."""
    return text
'''
        result = source_interface(source)
        self.assertTrue(result['complete'])
        self.assertEqual('source', result['origin'])
        self.assertEqual('Summarize a document.', result['description'])
        parameters = {item['name']: item for item in result['parameters']}
        self.assertEqual('positional_only', parameters['first']['kind'])
        self.assertEqual('positional_or_keyword', parameters['text']['kind'])
        self.assertTrue(parameters['text']['required'])
        self.assertFalse(parameters['text']['has_default'])
        self.assertFalse(parameters['text']['default_known'])
        self.assertNotIn('default', parameters['text'])
        self.assertEqual(100, parameters['limit']['default'])
        self.assertIsNone(parameters['nothing']['default'])
        self.assertTrue(parameters['nothing']['default_known'])
        self.assertTrue(parameters['dynamic']['has_default'])
        self.assertFalse(parameters['dynamic']['default_known'])
        self.assertNotIn('default', parameters['dynamic'])
        self.assertEqual('var_positional', parameters['extras']['kind'])
        self.assertEqual('keyword_only', parameters['enabled']['kind'])
        self.assertEqual('var_keyword', parameters['options']['kind'])
        self.assertEqual({'annotation': 'str'}, result['returns'])
        self.assertEqual(result, validate_interface(json.loads(json.dumps(result))))

    def test_decorated_rebound_and_missing_exports_are_honestly_incomplete(self):
        examples = [
            '@unknown\ndef run(value): return value\n',
            'def run(value): return value\nrun = wrapper(run)\n',
            'def run(value): return value\nif enabled:\n    run = other\n',
            'def run(value): return value\nrun, other = wrappers\n',
            'def other(value): return value\n',
            'run = factory()\n',
            'def run(value): return value\ndef run(): return None\n',
            'def run(value): return value\ndel run\n',
        ]
        for source in examples:
            with self.subTest(source=source):
                result = source_interface(source)
                self.assertFalse(result['complete'])
                self.assertEqual([], result['parameters'])
                self.assertTrue(result['limitations'])

    def test_annotations_are_text_and_dynamic_defaults_are_not_evaluated(self):
        result = source_interface('def run(value: dangerous() = dangerous()) -> dangerous(): pass')
        self.assertEqual('dangerous()', result['parameters'][0]['annotation'])
        self.assertFalse(result['parameters'][0]['default_known'])
        self.assertEqual('dangerous()', result['returns']['annotation'])
        bad = source_interface(b'not valid Python !!!')
        self.assertFalse(bad['complete'])
        self.assertIn('source_syntax_error', bad['limitations'])
        nested_tuple = source_interface('def run(value=[(1, 2)]): pass')['parameters'][0]
        self.assertTrue(nested_tuple['has_default'])
        self.assertFalse(nested_tuple['default_known'])

    def test_only_safe_typing_shapes_are_advisory(self):
        result = source_interface('''
from typing import TypedDict, Literal, NotRequired
class Document(TypedDict):
    body: str
    tags: NotRequired[list[str]]
def run(document: Document, mode: Literal["short", "long"] = "short") -> Document:
    return document
''')
        document, mode = result['parameters']
        self.assertEqual('typed_dict', document['shape']['kind'])
        self.assertTrue(document['shape']['advisory'])
        self.assertEqual([True, False], [field['required'] for field in document['shape']['fields']])
        self.assertEqual(['short', 'long'], mode['shape']['values'])
        self.assertEqual(document['shape'], result['returns']['shape'])
        fake = source_interface('class Literal: pass\ndef run(mode: Literal["short"]): pass')
        self.assertNotIn('shape', fake['parameters'][0])
        rebound = source_interface('from typing import Literal\nfrom custom import Literal\ndef run(mode: Literal["short"]): pass')
        self.assertNotIn('shape', rebound['parameters'][0])

    def test_legacy_descriptions_do_not_invent_callable_parameters(self):
        result = legacy_interface(('text: str', 'a batch of records'), 'str', 'Legacy task')
        self.assertFalse(result['complete'])
        self.assertEqual([], result['parameters'])
        self.assertEqual(['text: str', 'a batch of records'], result['legacy']['inputs'])
        self.assertEqual('legacy', result['origin'])

    def test_validation_rejects_unknown_or_inconsistent_fields(self):
        good = source_interface('def run(value=1): return value')
        for value in (good | {'extra': True}, good | {'schema': 2}, good | {'complete': 'yes'}, good | {'origin': []}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_interface(value)
        bad_parameter = dict(good['parameters'][0], default_known=False)
        with self.assertRaises(ValueError):
            validate_interface(good | {'parameters': [bad_parameter]})
        with self.assertRaises(ValueError):
            validate_interface(good | {'parameters': [dict(good['parameters'][0], kind=[])]})


if __name__ == '__main__':
    unittest.main()
