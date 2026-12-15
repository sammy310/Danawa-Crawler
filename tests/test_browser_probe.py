import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from danawa_browser_probe import (URL, ProbeStopped, decode_observation,
                                  expected_key, guard_status, is_target_response, run_probe)
from danawa_rsc import CatalogSchemaError
from test_rsc_catalog import item, source


def response(status=200, sort='NEW', size=30, page=1, mime='text/x-component', url=URL):
    args = dict(categoryCode='747', sortMethod=sort, page=page, listCount=size,
                viewMethod='LIST', zeroPriceYN='Y', addDelivery='N',
                bSearchOptionMultiCategoryYN='N', sCompanyCategoryYN='N')
    req = SimpleNamespace(method='POST', url=url, post_data=json.dumps([args]))
    return SimpleNamespace(status=status, url=url, request=req,
                           headers={'content-type': mime},
                           body=lambda: source([item(1, 'CPU', '정품')], size=size).encode())


class BrowserProbeTests(unittest.TestCase):
    def test_denial_stops(self):
        for status in (401, 403, 429, 503):
            with self.assertRaises(ProbeStopped):
                guard_status(status)

    def test_no_permission_no_browser(self):
        with patch('builtins.__import__', side_effect=AssertionError('unexpected import')):
            with self.assertRaises(CatalogSchemaError):
                run_probe('new')

    def test_response_matching(self):
        key = expected_key('new')
        self.assertTrue(is_target_response(response(), key))
        self.assertFalse(is_target_response(response(sort='BEST'), key))
        self.assertFalse(is_target_response(response(page=2), key))
        self.assertFalse(is_target_response(response(size=90), key))
        self.assertFalse(is_target_response(response(url='https://example.org/list/?cate=112747'), key))
        self.assertTrue(is_target_response(response(status=403, sort='BEST'), key))

    def test_success_decode(self):
        obs = decode_observation(response(), expected_key('new'))
        self.assertEqual(obs.page.products[0].code, 1)
        self.assertEqual(obs.key.sort, 'NEW')

    def test_bad_format_and_refusal(self):
        for r in (response(mime='text/html'), response(status=403), response(sort='BEST')):
            with self.assertRaises(CatalogSchemaError):
                decode_observation(r, expected_key('new'))

    def test_size_action(self):
        key = expected_key('size90')
        self.assertTrue(is_target_response(response(sort='BEST', size=90), key))
        self.assertEqual(decode_observation(response(sort='BEST', size=90), key).page.page_size, 90)

    def test_page2_key_and_matching(self):
        key = expected_key('page2')
        self.assertEqual((key.sort, key.page, key.size), ('BEST', 2, 30))
        self.assertTrue(is_target_response(response(sort='BEST', page=2), key))
        self.assertFalse(is_target_response(response(sort='BEST', page=1), key))
        self.assertFalse(is_target_response(response(sort='NEW', page=2), key))
