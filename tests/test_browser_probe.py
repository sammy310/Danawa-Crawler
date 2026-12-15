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


    def test_live_response_repairs_reversible_korean(self):
        r = response()
        name = '인텔 제온'
        label = '정품'
        def garble(value):
            return value.encode('utf-8').decode('latin-1')
        p = item(123, garble(name), garble(label))
        r.body = lambda: source([p]).encode('utf-8')
        obs = decode_observation(r, expected_key('new'))
        self.assertEqual(obs.page.products[0].name, name)
        self.assertEqual(obs.page.products[0].own_label, label)

    def test_unrecoverable_field_reports_location_without_raw_text(self):
        r = response()
        p = item(123, 'private-marker\ufffd')
        r.body = lambda: source([p]).encode('utf-8')
        with self.assertRaisesRegex(CatalogSchemaError,
                                    r'product=123, field=name.full, codepoints=U\+FFFD') as error:
            decode_observation(r, expected_key('new'))
        self.assertNotIn('private-marker', str(error.exception))

    def test_invalid_utf8_is_not_guessed_or_replaced(self):
        r = response()
        r.body = lambda: b'\xff'
        with self.assertRaisesRegex(CatalogSchemaError, 'Invalid UTF-8 response bytes at offset 0'):
            decode_observation(r, expected_key('new'))
