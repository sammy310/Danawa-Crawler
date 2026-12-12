import json
import unittest
from unittest.mock import patch

from danawa_audit import audit_har, audit_html, compare_fields
from danawa_contracts import STATIC_PRODUCT_LIST_CONTRACTS
from danawa_http import PRODUCT_LIST_ENDPOINT


class AuditTests(unittest.TestCase):
    def test_fields_report_names_not_values(self):
        result = compare_fields({'a': 'old', 'b': 'old'}, {'a': 'secret-value', 'new': 'secret'})
        self.assertEqual(result['changed_known_fields'], ['a'])
        self.assertEqual(result['missing_known_fields'], ['b'])
        self.assertEqual(result['additional_field_count'], 1)
        self.assertNotIn('secret', json.dumps(result))

    def entry(self, url, fields, status=200):
        return {'request': {'url': url, 'method': 'POST',
                            'headers': [{'name': 'Cookie', 'value': 'secret-cookie'}],
                            'postData': {'mimeType': 'application/x-www-form-urlencoded',
                                         'params': [{'name': k, 'value': v} for k, v in fields.items()]}},
                'response': {'status': status}}

    def test_har_detects_endpoint_and_field_drift_without_leaking_values(self):
        fields = dict(STATIC_PRODUCT_LIST_CONTRACTS['CPU']['fields'], page='1', sortMethod='NEW')
        changed = dict(fields, priceUnit='secret-value')
        har = {'log': {'entries': [
            self.entry(PRODUCT_LIST_ENDPOINT, fields),
            self.entry('https://prod.danawa.com/other/path?private=secret', changed, 403),
            self.entry('https://example.com/other', fields),
        ]}}
        with patch('requests.sessions.Session.request', side_effect=AssertionError('network forbidden')):
            result = audit_har(har, 'CPU')
        self.assertEqual(len(result), 2)
        self.assertTrue(result[0]['legacy_endpoint_matches'])
        self.assertEqual(result[0]['fields']['changed_known_fields'], [])
        self.assertFalse(result[1]['legacy_endpoint_matches'])
        self.assertEqual(result[1]['status'], 403)
        self.assertEqual(result[1]['fields']['changed_known_fields'], ['priceUnit'])
        self.assertNotIn('secret', json.dumps(result))

    def test_har_missing_form_is_inconclusive(self):
        har = {'log': {'entries': [{'request': {'url': PRODUCT_LIST_ENDPOINT, 'method': 'POST'},
                                   'response': {'status': 403}}]}}
        self.assertFalse(audit_har(har, 'CPU')[0]['form_available'])

    def test_html_uses_existing_parser_without_network(self):
        with patch('requests.sessions.Session.request', side_effect=AssertionError('network forbidden')):
            result = audit_html('<html>not a product list</html>', 'CPU')
        self.assertFalse(result['complete_legacy_bootstrap'])
        self.assertIsNone(result['bootstrap_fields'])
        self.assertIsNone(result['legacy_parser_product_count'])
