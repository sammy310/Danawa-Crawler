import unittest
from unittest.mock import patch

from danawa_browser_collection import BrowserPageProvider, PLAN, SPEC, WARMUP, run_collection
from danawa_catalog_collection import collect_category, PageKey
from danawa_rsc import CatalogSchemaError
from test_catalog_collection import observation


class BrowserCollectionTests(unittest.TestCase):
    def test_single_session_order_and_new_precedence(self):
        calls = []
        def transition(action, key):
            calls.append((action, key))
            if action == 'new':
                codes = range(1, 31)
            elif action == 'size90':
                codes = range(1, 91)
            elif action == 'page2':
                codes = range(141, 231)
            else:
                codes = range(51, 141)
            return observation(key.sort, key.page, codes, 638, size=key.size)
        preview = collect_category(SPEC, BrowserPageProvider(transition))
        self.assertEqual(calls, [('new', WARMUP), ('size90', PLAN[0]),
                                 ('best', PLAN[1]), ('page2', PLAN[2])])
        self.assertEqual(preview.raw_rows, 270)
        self.assertEqual(len(preview.rows), 230)
        self.assertEqual(preview.new_best_overlap, 40)
        self.assertEqual(preview.rows[50][1], 'NEW')

    def test_failure_stops_and_cannot_be_retried(self):
        calls = []
        def transition(action, key):
            calls.append(action)
            if action == 'size90':
                raise CatalogSchemaError('simulated refusal')
            return observation(key.sort, key.page, range(1, 31), 638, size=key.size)
        provider = BrowserPageProvider(transition)
        with self.assertRaises(CatalogSchemaError):
            collect_category(SPEC, provider)
        with self.assertRaises(CatalogSchemaError):
            provider.fetch(PLAN[0])
        self.assertEqual(calls, ['new', 'size90'])

    def test_out_of_order_and_other_category_rejected_before_action(self):
        for key in (PLAN[1], PageKey('112752', 'NEW', 1, 90)):
            provider = BrowserPageProvider(lambda *args: self.fail('unexpected action'))
            with self.assertRaises(CatalogSchemaError):
                provider.fetch(key)

    def test_missing_permission_does_not_import_playwright(self):
        with patch('builtins.__import__', side_effect=AssertionError('unexpected import')):
            with self.assertRaises(CatalogSchemaError):
                run_collection()

    def test_duplicate_best_rows_fail_collection(self):
        def transition(action, key):
            return observation(key.sort, key.page, range(1, key.size + 1), 638, size=key.size)
        with self.assertRaisesRegex(CatalogSchemaError, 'Duplicate representative across BEST'):
            collect_category(SPEC, BrowserPageProvider(transition))


    def test_warmup_and_collection_keys_are_distinct(self):
        self.assertNotIn(WARMUP, PLAN)
        self.assertEqual(len(set((WARMUP, *PLAN))), 4)
        self.assertEqual((WARMUP.sort, WARMUP.size), ('NEW', 30))
        self.assertEqual((PLAN[0].sort, PLAN[0].size), ('NEW', 90))

    def test_wrong_size_warmup_stops_before_next_action(self):
        calls = []
        def transition(action, key):
            calls.append(action)
            return observation('NEW', 1, range(1, 91), 638, size=90)
        provider = BrowserPageProvider(transition)
        with self.assertRaisesRegex(CatalogSchemaError, 'Invalid warmup observation'):
            collect_category(SPEC, provider)
        self.assertEqual(calls, ['new'])

    def test_best_failure_does_not_use_an_earlier_observation(self):
        calls = []
        def transition(action, key):
            calls.append(action)
            if action == 'best':
                raise CatalogSchemaError('missing BEST response')
            return observation(key.sort, key.page, range(1, key.size + 1),
                               638, size=key.size)
        with self.assertRaisesRegex(CatalogSchemaError, 'missing BEST response'):
            collect_category(SPEC, BrowserPageProvider(transition))
        self.assertEqual(calls, ['new', 'size90', 'best'])
