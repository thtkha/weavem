"""Structured failures are optional, bounded and preserve normal exceptions."""
import pickle
import unittest

from weavem.diagnostics import Diagnostic
from weavem.errors import TaskError, serialize_error


class CoreErrorTests(unittest.TestCase):
    def test_optional_error_contract_roundtrips_and_preserves_causes(self):
        error = TaskError('input.missing', 'Supply text', 'text', 'Set the text argument', False)
        restored = pickle.loads(pickle.dumps(error))
        self.assertEqual(error, restored)
        outer = RuntimeError('operation failed'); outer.__cause__ = error
        self.assertEqual({'type': 'RuntimeError', 'code': 'input.missing', 'message': 'Supply text',
                          'input': 'text', 'remediation': 'Set the text argument', 'retryable': False},
                         serialize_error(outer))
        self.assertEqual('Supply text', str(error))

    def test_arbitrary_errors_and_unicode_are_bounded_without_locals(self):
        result = serialize_error(ValueError('é' * 10000), limit=33)
        self.assertEqual({'type', 'message'}, set(result))
        self.assertLessEqual(sum(len(v.encode('utf-8')) for v in result.values()), 33)
        self.assertEqual({'type': '', 'message': ''}, serialize_error(ValueError('x'), limit=0))
        error = ValueError('cycle'); error.__cause__ = error
        self.assertEqual('cycle', serialize_error(error)['message'])

    def test_bad_string_conversion_is_contained_but_process_control_is_not(self):
        class Broken(Exception):
            def __str__(self): raise ValueError('bad string')
        class Interrupting(Exception):
            def __str__(self): raise KeyboardInterrupt()
        self.assertEqual('<unprintable error>', serialize_error(Broken())['message'])
        with self.assertRaises(KeyboardInterrupt): serialize_error(Interrupting())

    def test_validation_and_diagnostic_mapping_are_explicit(self):
        for args in (('', 'message'), ('code', ''), ('code', 'message', None, None, 'yes')):
            with self.assertRaises(ValueError): TaskError(*args)
        diagnostic = Diagnostic('flow.invalid', 'Bad declaration', '/project/flows/bad.toml', remediation='Fix metadata')
        self.assertEqual('error', diagnostic.to_mapping()['severity'])
        self.assertEqual('Fix metadata', diagnostic.to_mapping()['remediation'])
        for kwargs in ({'severity': 'fatal'}, {'location': ''}, {'code': ''}):
            options = {'code': 'code', 'message': 'message', 'location': 'location'} | kwargs
            with self.assertRaises(ValueError): Diagnostic(**options)
        with self.assertRaises(ValueError): serialize_error(ValueError('x'), limit=-1)
