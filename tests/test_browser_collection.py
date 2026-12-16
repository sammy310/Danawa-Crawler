import unittest
from dataclasses import replace
from unittest.mock import patch

from danawa_browser_collection import (BrowserPageProvider, PLAN, SPEC, WARMUP, PREVIEW_SCOPES,
                                       plan_for, run_collection, action_timings)
from danawa_catalog_collection import collect_category, PageKey, CategorySpec, read_categories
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
        provider = BrowserPageProvider(transition)
        preview = collect_category(SPEC, provider)
        self.assertEqual(tuple(obs.key for obs in provider.observations), PLAN)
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


    def test_full_cpu_plan_uses_four_best_pages_without_revisiting(self):
        calls = []
        def transition(action, key):
            calls.append((action, key))
            start = 1 if key.sort == 'NEW' else 101 + (key.page - 1) * 90
            return observation(key.sort, key.page, range(start, start + key.size),
                               638, size=key.size)
        spec = CategorySpec('CPU', '112747', 4)
        preview = collect_category(spec, BrowserPageProvider(transition, best_pages=4))
        self.assertEqual([a for a, _ in calls],
                         ['new', 'size90', 'best', 'page2', 'page3', 'page4'])
        self.assertEqual(tuple(k for _, k in calls), (WARMUP, *plan_for(4)))
        self.assertEqual((preview.raw_rows, len(preview.rows)), (450, 450))

    def test_full_plan_stops_at_last_actual_page(self):
        calls = []
        def transition(action, key):
            calls.append(action)
            start = (key.page - 1) * key.size + 1
            return observation(key.sort, key.page,
                               range(start, min(100, start + key.size - 1) + 1),
                               100, size=key.size)
        preview = collect_category(CategorySpec('CPU', '112747', 4),
                                   BrowserPageProvider(transition, best_pages=4))
        self.assertEqual(calls, ['new', 'size90', 'best', 'page2'])
        self.assertEqual((preview.raw_rows, len(preview.rows)), (190, 100))

    def test_full_plan_rejects_skipping_page(self):
        def transition(action, key):
            return observation(key.sort, key.page, range(1, key.size + 1),
                               638, size=key.size)
        provider = BrowserPageProvider(transition, best_pages=4)
        provider.fetch(plan_for(4)[0])
        provider.fetch(plan_for(4)[1])
        with self.assertRaisesRegex(CatalogSchemaError, 'out-of-order'):
            provider.fetch(plan_for(4)[3])
        with self.assertRaisesRegex(CatalogSchemaError, 'already failed'):
            provider.fetch(plan_for(4)[2])

    def test_invalid_cap_rejected(self):
        for cap in (0, 5, True):
            with self.assertRaises(CatalogSchemaError):
                plan_for(cap)


    def test_ram_ssd_vga_bounded_plans_and_category_identity(self):
        for category, code in (('RAM', '112752'), ('SSD', '112760'), ('VGA', '112753')):
            with self.subTest(category=category):
                calls = []
                def transition(action, key):
                    calls.append((action, key))
                    start = 1 if key.sort == 'NEW' else 101 + (key.page - 1) * 90
                    obs = observation(key.sort, key.page, range(start, start + key.size),
                                      638, size=key.size)
                    return replace(obs, key=key)
                provider = BrowserPageProvider(transition, category=category)
                preview = collect_category(CategorySpec(category, code, 2), provider)
                self.assertEqual([action for action, _ in calls], ['new','size90','best','page2'])
                self.assertTrue(all(key.category_id == code for _, key in calls))
                self.assertEqual(preview.raw_rows, 270)
                self.assertEqual(len(preview.rows), 270)
                self.assertEqual(tuple(obs.key for obs in provider.observations),
                                 plan_for(2, category=category))

    def test_new_categories_cannot_exceed_scope_or_mix_observations(self):
        for category, cap in (('RAM', 10), ('SSD', 5), ('VGA', 10)):
            with self.assertRaises(CatalogSchemaError):
                plan_for(cap + 1, category=category)
            provider = BrowserPageProvider(lambda *args: self.fail('unexpected action'),
                                           category=category)
            with self.assertRaises(CatalogSchemaError):
                provider.fetch(PLAN[0])
        with self.assertRaises(CatalogSchemaError):
            plan_for(2, category='Synthetic')

    def test_wrong_category_warmup_rejected(self):
        provider = BrowserPageProvider(
            lambda action, key: observation('NEW', 1, range(1, 31), 638, size=30),
            category='RAM')
        with self.assertRaisesRegex(CatalogSchemaError, 'Invalid warmup observation'):
            provider.fetch(plan_for(2, category='RAM')[0])


    def test_ram_full_scope_stops_at_partial_final_page(self):
        calls = []
        def transition(action, key):
            calls.append((action, key))
            start = (key.page - 1) * key.size + 1
            obs = observation(key.sort, key.page,
                              range(start, min(668, start + key.size - 1) + 1),
                              668, size=key.size)
            return replace(obs, key=key)
        preview = collect_category(CategorySpec('RAM', '112752', 10),
                                   BrowserPageProvider(transition, category='RAM', best_pages=10))
        self.assertEqual([a for a, _ in calls],
                         ['new', 'size90', 'best', *(f'page{n}' for n in range(2,9))])
        self.assertEqual((preview.raw_rows, len(preview.rows), preview.new_best_overlap),
                         (758, 668, 90))
        self.assertEqual(preview.requested_pages[-1].page, 8)

    def test_ssd_full_scope_stops_at_configured_cap(self):
        calls = []
        def transition(action, key):
            calls.append((action, key))
            start = 1 if key.sort == 'NEW' else 101 + (key.page - 1) * 90
            obs = observation(key.sort, key.page, range(start, start + key.size),
                              1041, size=key.size)
            return replace(obs, key=key)
        preview = collect_category(CategorySpec('SSD', '112760', 5),
                                   BrowserPageProvider(transition, category='SSD', best_pages=5))
        self.assertEqual([a for a, _ in calls],
                         ['new', 'size90', 'best', 'page2', 'page3', 'page4', 'page5'])
        self.assertEqual((preview.raw_rows, len(preview.rows)), (540, 540))

    def test_two_digit_page_action_in_full_ram_plan(self):
        self.assertEqual(plan_for(10, category='RAM')[-1], PageKey('112752','BEST',10,90))


    def test_vga_full_scope_and_partial_tenth_page(self):
        calls = []
        def transition(action, key):
            calls.append((action, key))
            start = (key.page - 1) * key.size + 1
            obs = observation(key.sort, key.page,
                              range(start, min(867, start + key.size - 1) + 1),
                              867, size=key.size)
            return replace(obs, key=key)
        provider = BrowserPageProvider(transition, category='VGA', best_pages=10)
        preview = collect_category(CategorySpec('VGA', '112753', 10), provider)
        self.assertEqual([a for a, _ in calls],
                         ['new', 'size90', 'best', *(f'page{n}' for n in range(2,11))])
        self.assertTrue(all(key.category_id == '112753' for _, key in calls))
        self.assertEqual(len(provider.observations[-1].page.products), 57)
        self.assertEqual(preview.requested_pages[-1], PageKey('112753', 'BEST', 10, 90))
        self.assertEqual((preview.raw_rows, len(preview.rows), preview.new_best_overlap),
                         (957, 867, 90))


    def test_all_configured_categories_have_bounded_plans(self):
        configured = read_categories('CrawlingCategory.csv')
        self.assertEqual(set(PREVIEW_SCOPES), set(configured))
        for name, spec in configured.items():
            with self.subTest(category=name):
                cap = spec.best_page_cap
                self.assertEqual(PREVIEW_SCOPES[name], (spec.category_id, cap))
                self.assertLessEqual(cap, spec.best_page_cap)
                self.assertEqual(plan_for(cap, category=name)[-1],
                                 PageKey(spec.category_id, 'BEST', cap, 90))
                with self.assertRaises(CatalogSchemaError):
                    plan_for(cap + 1, category=name)
                calls = []
                def transition(action, key):
                    calls.append((action, key))
                    start = 1 if key.sort == 'NEW' else 101 + (key.page - 1)*90
                    return replace(observation(key.sort, key.page,
                                               range(start, start + key.size),
                                               638, size=key.size), key=key)
                provider = BrowserPageProvider(transition, category=name)
                preview = collect_category(CategorySpec(name, spec.category_id, 2), provider)
                self.assertEqual(len(preview.rows), 270)
                self.assertEqual([a for a, _ in calls], ['new','size90','best','page2'])
                self.assertTrue(all(k.category_id == spec.category_id for _, k in calls))


    def test_action_timings_separate_wait_decode_and_dom(self):
        label = 'page2:BEST:2:90'
        phases = [(label + ':' + n, v) for n,v in zip(
            ('prepare','ui_click','response_wait','decode','dom_parity'),
            (10.0,12.0,12.25,12.5,13.0))]
        self.assertEqual(action_timings(phases, label, 17.0),
                         {'prepare': 2.0, 'ui_click': 0.25, 'response_wait': 0.25,
                          'decode': 0.5, 'dom_parity': 4.0, 'total': 7.0})
        with self.assertRaises(CatalogSchemaError):
            action_timings(phases, label, 12.0)

    def test_end_inspection_has_no_click_and_stops_on_denial(self):
        from danawa_browser_steps import inspect_pagination_end
        from unittest.mock import Mock
        page = Mock()
        stop = Mock()
        with patch('danawa_browser_steps.pagination_snapshot', return_value={'controls': []}) as snap, \
             patch('danawa_browser_steps.catalog_bottom_snapshot',
                   return_value={'found': True}) as scroll, \
             patch('danawa_browser_steps.pagination_neighborhood',
                   return_value={'found': True, 'controls': []}) as near:
            result = inspect_pagination_end(page, check_stopped=stop)
            near.assert_called_once_with(page)
            self.assertTrue(result['neighborhood']['found'])
            self.assertEqual(result['pagination_clicks'], 0)
            self.assertEqual(snap.call_count, 4)
            scroll.assert_called_once_with(page, scroll=True)
            self.assertEqual([c.args[0] for c in page.wait_for_timeout.call_args_list],
                             [250,750,1500])
            page.get_by_role.assert_not_called()
            stop.side_effect = CatalogSchemaError('simulated denial')
            with self.assertRaises(CatalogSchemaError):
                inspect_pagination_end(page, check_stopped=stop)
            self.assertEqual(snap.call_count, 4)


    def test_speaker_boundary_is_one_explicit_transition(self):
        calls = []
        def transition(action, key):
            calls.append((action, key))
            start = (key.page - 1) * key.size + 1
            return replace(observation(key.sort, key.page,
                                       range(start, start + key.size), 1881,
                                       size=key.size), key=key)
        provider = BrowserPageProvider(transition, category='Speaker', best_pages=11)
        preview = collect_category(CategorySpec('Speaker', '11252452', 11), provider)
        self.assertEqual([a for a, _ in calls],
                         ['new', 'size90', 'best', *(f'page{n}' for n in range(2,11)),
                          'next_group'])
        self.assertEqual(preview.requested_pages[-1], PageKey('11252452', 'BEST', 11, 90))
        self.assertEqual((preview.raw_rows, len(preview.rows), preview.new_best_overlap),
                         (1080, 990, 90))
        with self.assertRaises(CatalogSchemaError):
            plan_for(21, category='Speaker')
        with self.assertRaises(CatalogSchemaError):
            plan_for(26, category='Monitor')

    def test_failed_group_transition_is_not_retried(self):
        calls = []
        def transition(action, key):
            calls.append(action)
            if action == 'next_group':
                raise CatalogSchemaError('group changed without matching response')
            start = (key.page - 1) * key.size + 1
            return replace(observation(key.sort, key.page,
                                       range(start, start + key.size), 1881,
                                       size=key.size), key=key)
        provider = BrowserPageProvider(transition, category='Speaker', best_pages=11)
        with self.assertRaisesRegex(CatalogSchemaError, 'without matching response'):
            collect_category(CategorySpec('Speaker', '11252452', 11), provider)
        with self.assertRaisesRegex(CatalogSchemaError, 'already failed'):
            provider.fetch(plan_for(11, category='Speaker')[-1])
        self.assertEqual(calls.count('next_group'), 1)


    def test_monitor_two_boundaries_and_sequential_second_group(self):
        calls = []
        def transition(action, key):
            calls.append((action, key))
            start = (key.page - 1) * key.size + 1
            return replace(observation(key.sort, key.page,
                                       range(start, start + key.size), 4723,
                                       size=key.size), key=key)
        provider = BrowserPageProvider(transition, category='Monitor', best_pages=21)
        preview = collect_category(CategorySpec('Monitor', '112757', 21), provider)
        self.assertEqual([a for a, _ in calls],
                         ['new', 'size90', 'best', *(f'page{n}' for n in range(2,11)),
                          'next_group', *(f'page{n}' for n in range(12,21)), 'next_group'])
        self.assertEqual([k.page for a, k in calls if a == 'next_group'], [11, 21])
        self.assertEqual(preview.requested_pages[-1], PageKey('112757', 'BEST', 21, 90))
        self.assertEqual((preview.raw_rows, len(preview.rows), preview.new_best_overlap),
                         (1980, 1890, 90))
        self.assertEqual(len(calls), 23)

    def test_speaker_full_scope_and_earphone_natural_end(self):
        for category, code, count, cap, expected_last in (
                ('Speaker', '11252452', 1881, 20, 20),
                ('Earphone', '11252571', 350, 20, 4)):
            with self.subTest(category=category):
                calls = []
                def transition(action, key):
                    calls.append((action, key))
                    start = (key.page - 1) * key.size + 1
                    return replace(observation(key.sort, key.page,
                                               range(start, min(count, start+key.size-1)+1),
                                               count, size=key.size), key=key)
                provider = BrowserPageProvider(transition, category=category, best_pages=cap)
                preview = collect_category(CategorySpec(category, code, cap), provider)
                self.assertEqual(preview.requested_pages[-1].page, expected_last)
                self.assertEqual([k.page for a, k in calls if a == 'next_group'],
                                 [11] if expected_last == 20 else [])
                self.assertEqual(preview.raw_rows, 90 + min(count, cap*90))


    def test_full_thirty_page_laptop_plan_stops_at_configured_cap(self):
        calls = []
        def transition(action, key):
            calls.append((action, key))
            start = (key.page - 1) * key.size + 1
            return replace(observation(key.sort, key.page,
                                       range(start, start + key.size), 20322,
                                       size=key.size), key=key)
        provider = BrowserPageProvider(transition, category='Laptop', best_pages=30)
        preview = collect_category(CategorySpec('Laptop', '112758', 30), provider)
        self.assertEqual(len(calls), 32)
        self.assertEqual([k.page for a, k in calls if a == 'next_group'], [11,21])
        self.assertEqual(preview.requested_pages[-1], PageKey('112758', 'BEST', 30, 90))
        self.assertEqual((preview.raw_rows, len(preview.rows), preview.new_best_overlap),
                         (2790, 2700, 90))
        with self.assertRaises(CatalogSchemaError):
            plan_for(31, category='Laptop')


    def test_gc_requires_explicit_profiling_and_valid_interval(self):
        for kwargs in ({'gc_interval': 3}, {'gc_interval': -1, 'profile_browser': True},
                       {'gc_interval': 31, 'profile_browser': True},
                       {'gc_interval': True, 'profile_browser': True}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaisesRegex(CatalogSchemaError, 'GC interval'):
                    run_collection(permitted=True, **kwargs)
