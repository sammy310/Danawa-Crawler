import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from danawa_browser_probe import (URL, ActionTrace, ProbeStopped, decode_observation,
                                  expected_key, guard_status, is_target_response, run_probe)
from danawa_rsc import CatalogSchemaError
from danawa_catalog_collection import PageKey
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


    def test_trace_distinguishes_matched_other_and_unrecognized(self):
        trace = ActionTrace(expected_key('new'))
        matching = response()
        other = response(sort='BEST')
        unknown = response()
        unknown.request.post_data = 'private-unrecognized-payload'
        for r in (matching, other, unknown):
            trace.request(r.request)
            trace.response(r)
        trace.failed(matching.request)
        trace.request(response(url='https://example.org/list/?cate=112747').request)
        self.assertEqual(trace.summary()['counts'], {
            'request_matched': 1, 'request_other_key': 1, 'request_unrecognized': 1,
            'response_matched': 1, 'response_other_key': 1, 'response_unrecognized': 1,
            'failed_matched': 1})
        self.assertEqual(trace.summary()['http_statuses'], {200: 3})
        self.assertEqual(trace.summary()['rejected_request_profiles'],
                         [{'count': 1, 'reason': 'invalid_json'}])
        self.assertNotIn('private-unrecognized-payload', str(trace.summary()))

    def test_trace_records_refusal_and_ignores_non_post(self):
        trace = ActionTrace(expected_key('new'))
        denied = response(status=403)
        trace.request(denied.request)
        trace.response(denied)
        get = response()
        get.request.method = 'GET'
        trace.request(get.request)
        trace.response(get)
        self.assertEqual(trace.summary(), {'counts': {
            'request_matched': 1, 'response_matched': 1}, 'http_statuses': {403: 1}})


    def test_response_and_trace_bound_to_selected_category(self):
        for code, inner in (('112752','752'), ('112760','760'), ('112753','753')):
            with self.subTest(code=code):
                url = 'https://prod.danawa.com/list/?cate=' + code
                key = PageKey(code, 'NEW', 1, 30)
                r = response(url=url)
                args = json.loads(r.request.post_data)
                args[0]['categoryCode'] = inner
                r.request.post_data = json.dumps(args)
                self.assertTrue(is_target_response(r, key))
                self.assertFalse(is_target_response(r, expected_key('new')))
                self.assertEqual(decode_observation(r, key).key, key)
                trace = ActionTrace(key)
                trace.request(r.request)
                trace.response(r)
                trace.request(response().request)
                self.assertEqual(trace.summary()['counts'],
                                 {'request_matched': 1, 'response_matched': 1})
                args[0]['categoryCode'] = '747'
                r.request.post_data = json.dumps(args)
                self.assertFalse(is_target_response(r, key))
                r.status = 403
                self.assertTrue(is_target_response(r, key))
                with self.assertRaises(ProbeStopped):
                    decode_observation(r, key)


    def test_headset_and_speaker_special_request_identity(self):
        for code, inner, flag in (('11252451', '38749', 'N'),
                                  ('11252452', '52452', 'Y')):
            with self.subTest(category=code):
                key = PageKey(code, 'NEW', 1, 30)
                r = response(url='https://prod.danawa.com/list/?cate=' + code)
                args = json.loads(r.request.post_data)
                args[0].update(categoryCode=inner, bSearchOptionMultiCategoryYN=flag)
                r.request.post_data = json.dumps(args)
                self.assertTrue(is_target_response(r, key))
                self.assertEqual(decode_observation(r, key).key, key)
                args[0]['bSearchOptionMultiCategoryYN'] = 'N' if flag == 'Y' else 'Y'
                r.request.post_data = json.dumps(args)
                self.assertFalse(is_target_response(r, key))


    def test_decode_subphases_read_body_once_and_keep_validation(self):
        r = response()
        from unittest.mock import Mock
        body = r.body()
        r.body = Mock(return_value=body)
        metrics = {}
        with patch('danawa_browser_probe.monotonic', side_effect=[1, 2, 5, 6, 8]):
            obs = decode_observation(r, expected_key('new'), profile=metrics)
        r.body.assert_called_once_with()
        self.assertEqual(obs.page.products[0].code, 1)
        self.assertEqual(metrics, {'response_validation': 1, 'body_read': 3,
                                   'utf8': 1, 'rsc_parse': 2, 'total': 7,
                                   'body_bytes': len(body), 'products': 1, 'variants': 0})
        r.status = 403
        refused_metrics = {}
        with self.assertRaises(ProbeStopped):
            decode_observation(r, expected_key('new'), profile=refused_metrics)
        self.assertEqual(refused_metrics, {})
        r.body.assert_called_once_with()


    def test_browser_network_timing_only_reports_valid_relative_durations(self):
        from danawa_browser_probe import request_timing_profile
        r = response()
        r.request.timing = {'startTime': 123456789, 'requestStart': 20.0,
                            'responseStart': 100.5, 'responseEnd': 430.75}
        metrics = {}
        decode_observation(r, expected_key('new'), profile=metrics)
        self.assertEqual(metrics['browser_network_timing'],
                         {'request_to_headers_ms': 80.5, 'headers_to_complete_ms': 330.25})
        r.request.timing['responseEnd'] = -1
        self.assertEqual(request_timing_profile(r.request), {'request_to_headers_ms': 80.5})
        r.request.timing['responseStart'] = float('nan')
        self.assertEqual(request_timing_profile(r.request), {})
