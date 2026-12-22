"""Focused checks for the installed editor's review-and-apply smoke helper."""

import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock, call
from urllib.error import HTTPError

from _support import ROOT, workspace


def response(data):
    return json.dumps(data).encode(), 'application/json'


class InstalledEditorScriptTests(unittest.TestCase):
    def setUp(self):
        self.save = runpy.run_path(str(ROOT / 'scripts/verify-installed-editor.py'))['_save_reviewed_flow']
        self.project = Path(self.enterContext(workspace('installed-editor-review-')))
        self.source = self.project / 'pipelines/installed_identity.py'
        self.endpoint = '/api/flows/installed_identity'
        self.candidate = {'graph': {'name': 'installed_identity'}, 'layout': None, 'expectedRevision': None}
        self.approved = {'allowed': True, 'reviewToken': 'approved-token', 'currentRevision': None,
                         'source': '# approved Python\n'}
        self.saved = {'revision': 'applied-revision', 'source': self.approved['source']}
        self.review_call = call(self.endpoint, self.candidate | {'mode': 'review'}, token='session')

    def test_apply_sends_the_reviewed_candidate_and_confirms_authoritative_reopen(self):
        def request(_endpoint, payload=None, *, token):
            if payload is not None and payload.get('mode') == 'review':
                return response(self.approved)
            if payload is not None:
                self.source.parent.mkdir()
                self.source.write_bytes(self.approved['source'].encode())
            return response(self.saved)

        request = Mock(side_effect=request)
        self.assertEqual(self.saved, self.save(request, self.project, self.candidate, 'session'))
        self.assertEqual([
            self.review_call,
            call(self.endpoint, self.candidate | {'reviewToken': 'approved-token'}, token='session'),
            call(self.endpoint, token='session'),
        ], request.call_args_list)

    def test_refused_or_unapproved_review_never_applies(self):
        for allowed in (False, None, 'true'):
            with self.subTest(allowed=allowed):
                request = Mock(return_value=response(self.approved | {'allowed': allowed}))
                with self.assertRaisesRegex(RuntimeError, 'review refused'):
                    self.save(request, self.project, self.candidate, 'session')
                self.assertEqual([self.review_call], request.call_args_list)

    def test_missing_or_invalid_review_token_never_applies(self):
        for token in ({}, {'reviewToken': ''}, {'reviewToken': '  '}, {'reviewToken': 1}):
            with self.subTest(token=token):
                review = {key: value for key, value in self.approved.items() if key != 'reviewToken'} | token
                request = Mock(return_value=response(review))
                with self.assertRaisesRegex(RuntimeError, 'no valid review token'):
                    self.save(request, self.project, self.candidate, 'session')
                self.assertEqual([self.review_call], request.call_args_list)

    def test_http_refusal_stops_before_apply(self):
        request = Mock(side_effect=HTTPError(self.endpoint, 409, 'Conflict', None, None))
        with self.assertRaises(HTTPError):
            self.save(request, self.project, self.candidate, 'session')
        self.assertEqual([self.review_call], request.call_args_list)

    def test_detects_review_writes_before_apply(self):
        def mutating_review(*args, **kwargs):
            self.source.parent.mkdir()
            self.source.write_bytes(self.approved['source'].encode())
            return response(self.approved)

        request = Mock(side_effect=mutating_review)
        with self.assertRaisesRegex(RuntimeError, 'review changed the project'):
            self.save(request, self.project, self.candidate, 'session')
        self.assertEqual([self.review_call], request.call_args_list)

    def test_detects_mismatched_review_revision_or_blank_source_before_apply(self):
        for change in ({'currentRevision': 'stale-revision'}, {'source': ''}):
            with self.subTest(change=change):
                request = Mock(return_value=response(self.approved | change))
                with self.assertRaisesRegex(RuntimeError, 'unexpected revision or source'):
                    self.save(request, self.project, self.candidate, 'session')
                self.assertEqual([self.review_call], request.call_args_list)

    def test_detects_apply_reopen_or_disk_mismatch(self):
        self.source.parent.mkdir()
        source = self.approved['source']
        for applied, reopened, disk, error in (
            ({'revision': ''}, {}, source, 'revision did not match'),
            ({}, {'revision': 'another-revision'}, source, 'revision did not match'),
            ({'source': '# unexpected\n'}, {}, source, 'source did not match'),
            ({}, {'source': '# unexpected\n'}, source, 'source did not match'),
            ({}, {}, '# unexpected\n', 'source did not match'),
        ):
            with self.subTest(applied=applied, reopened=reopened, disk=disk):
                self.source.write_bytes(disk.encode())
                request = Mock(side_effect=[response(self.approved), response(self.saved | applied),
                                            response(self.saved | reopened)])
                with self.assertRaisesRegex(RuntimeError, error):
                    self.save(request, self.project, self.candidate, 'session')
