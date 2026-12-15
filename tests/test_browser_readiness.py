import unittest

from danawa_browser_readiness import (CatalogActivity, QUIET_SECONDS, MIN_SETTLE,
                                      MAX_QUIET_GRACE, wait_initial_ready)
from danawa_rsc import CatalogSchemaError
from unittest.mock import patch
from types import SimpleNamespace


class BrowserReadinessTests(unittest.TestCase):
    def test_pending_catalog_request_blocks_quiet(self):
        now = [0.0]
        activity = CatalogActivity(clock=lambda: now[0])
        class Request:
            method = 'POST'
            url = 'https://prod.danawa.com/list/?cate=112747'
        req = Request()
        activity.request(req)
        now[0] = 10.0
        self.assertFalse(activity.quiet())
        activity.finished(req)
        self.assertFalse(activity.quiet())
        now[0] += QUIET_SECONDS + 0.01
        self.assertTrue(activity.quiet())
        self.assertEqual(activity.summary(), {'catalog_requests_started': 1,
                                              'catalog_requests_completed': 1,
                                              'catalog_requests_pending': 0})

    def test_unrelated_requests_do_not_block_readiness(self):
        now = [0.0]
        activity = CatalogActivity(clock=lambda: now[0])
        for req in (SimpleNamespace(method='GET', url='https://prod.danawa.com/list/'),
                    SimpleNamespace(method='POST', url='https://example.org/list/')):
            activity.request(req)
        now[0] = 2.0
        self.assertTrue(activity.quiet())
        self.assertEqual(activity.summary()['catalog_requests_started'], 0)


    def test_interactive_document_with_stable_ui_and_quiet(self):
        state = {'document_ready': 'interactive', 'selected_sort': ['인기상품순'],
                 'page_size': ['30'], 'primary_titles': 30, 'new_control_ready': True}
        now = [0.0]
        activity = CatalogActivity(clock=lambda: now[0])
        page = SimpleNamespace(wait_for_timeout=lambda ms: now.__setitem__(0, now[0] + ms/1000))
        with patch('danawa_browser_readiness.ui_snapshot', return_value=state):
            result = wait_initial_ready(page, activity, check_stopped=lambda: None,
                                        clock=lambda: now[0], timeout=10000)
        self.assertEqual(result['readiness_basis'], 'stable_ui_and_quiet')
        self.assertGreaterEqual(result['stable_ui_seconds'], MIN_SETTLE)

    def test_auxiliary_pending_does_not_block_stable_ui_indefinitely(self):
        now = [0.0]
        activity = CatalogActivity(clock=lambda: now[0])
        class Request:
            method = 'POST'
            url = 'https://prod.danawa.com/list/?cate=112747'
        activity.request(Request())
        page = SimpleNamespace(wait_for_timeout=lambda ms: now.__setitem__(0, now[0] + ms/1000))
        state = {'document_ready': 'interactive', 'selected_sort': ['인기상품순'],
                 'page_size': ['30'], 'primary_titles': 30, 'new_control_ready': True}
        with patch('danawa_browser_readiness.ui_snapshot', return_value=state):
            result = wait_initial_ready(page, activity, check_stopped=lambda: None,
                                        clock=lambda: now[0], timeout=10000)
        self.assertEqual(result['readiness_basis'], 'stable_ui_after_auxiliary_grace')
        self.assertEqual(result['catalog_requests_pending'], 1)
        self.assertGreaterEqual(result['stable_ui_seconds'], MAX_QUIET_GRACE)

    def test_unready_control_times_out_with_state(self):
        now = [0.0]
        activity = CatalogActivity(clock=lambda: now[0])
        page = SimpleNamespace(wait_for_timeout=lambda ms: now.__setitem__(0, now[0] + ms/1000))
        state = {'document_ready': 'complete', 'selected_sort': ['인기상품순'],
                 'page_size': ['30'], 'primary_titles': 30, 'new_control_ready': False}
        with patch('danawa_browser_readiness.ui_snapshot', return_value=state):
            with self.assertRaisesRegex(CatalogSchemaError, '"new_control_ready": false'):
                wait_initial_ready(page, activity, check_stopped=lambda: None,
                                   clock=lambda: now[0], timeout=5000)

    def test_denial_check_is_not_waived_by_grace(self):
        now = [0.0]
        activity = CatalogActivity(clock=lambda: now[0])
        page = SimpleNamespace(wait_for_timeout=lambda ms: now.__setitem__(0, now[0] + ms/1000))
        state = {'document_ready': 'interactive', 'selected_sort': ['인기상품순'],
                 'page_size': ['30'], 'primary_titles': 30, 'new_control_ready': True}
        def stop():
            if now[0] >= 1:
                raise CatalogSchemaError('HTTP 403')
        with patch('danawa_browser_readiness.ui_snapshot', return_value=state):
            with self.assertRaisesRegex(CatalogSchemaError, 'HTTP 403'):
                wait_initial_ready(page, activity, check_stopped=stop,
                                   clock=lambda: now[0], timeout=5000)
