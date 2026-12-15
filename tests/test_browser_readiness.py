import unittest

from danawa_browser_readiness import CatalogActivity, QUIET_SECONDS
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
