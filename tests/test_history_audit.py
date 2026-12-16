import io
import unittest

from danawa_history_audit import audit_identity_groups, compare_history, compare_collection_history, read_history, shape, shape_changes
from danawa_catalog_collection import CaptureProvider, CategorySpec, collect_category
from test_catalog_collection import observation
from danawa_rsc import CatalogSchemaError, parse_catalog
from danawa_rsc_csv import preview_rows
from test_rsc_catalog import item, source


class HistoryAuditTests(unittest.TestCase):
    def test_hidden_slots_and_order_match_legacy(self):
        p = item(100, 'CPU', '정품')
        p['bundleProductList'] = [
            item(103, '', '중고', visible=False),
            item(100, '', '정품', rank=1),
            item(101, '', '벌크', visible=False),
            item(102, '', '해외구매', rank=2),
            item(104, '', '기타', visible=False)]
        page = parse_catalog(source([p]))
        value = preview_rows(page)[0][2]
        self.assertEqual(value, '_정품_120,000||_해외구매_120,000|')
        self.assertEqual(shape(value), shape('_정품_110,000||_해외구매_130,000|'))

    def test_shape_preserves_rank_labels_units_order_and_hidden(self):
        base = '_16GB_5,000원/1GB_80,000|32GB_3,750원/1GB_120,000'
        self.assertEqual(shape(base), shape('_16GB_6,000원/1GB_96,000|32GB_4,000원/1GB_128,000'))
        for different in (base[1:], '|'.join(reversed(base.split('|'))),
                          base+'|', base.replace('1GB', '1TB')):
            self.assertNotEqual(shape(base), shape(different))
        self.assertIsNone(shape('판매점_가격미상'))

    def test_variant_identity_is_candidate_not_merge(self):
        p = item(100, 'CPU', '정품')
        p['bundleProductList'] = [item(100, '', '정품', rank=1),
                                  item(101, '', '벌크', rank=2)]
        page = parse_catalog(source([p]))
        history = {101: ('CPU', '_벌크_110,000', '_벌크_110,000')}
        result = compare_history(page, history)
        self.assertEqual(result['counts']['missing_id_with_variant_candidates'], 1)
        self.assertEqual(result['details'][0]['historical_variant_ids'], [101])
        self.assertEqual(result['automatic_merges'], 0)
        self.assertNotIn(100, history)

    def test_latest_missing_distinct_from_missing_id(self):
        page = parse_catalog(source([item(100, 'CPU', '정품')]))
        result = compare_history(page, {100: ('CPU', '0', '정품_100,000')})
        self.assertEqual(result['counts']['matched_id'], 1)
        self.assertEqual(result['counts']['no_latest_observation'], 1)
        self.assertTrue(result['details'][0]['has_prior_observation'])

    def test_csv_read_and_bad_rows(self):
        header = 'Id,Name,2026-11-22 10:00:00,2026-11-23 10:00:00\n'
        date, history = read_history(io.StringIO(header+'100,CPU,"정품_120,000",0\n'))
        self.assertEqual(date, '2026-11-23 10:00:00')
        self.assertEqual(history[100], ('CPU', '0', '정품_120,000'))
        for bad in ('100,CPU,0\n', '100,CPU,0,0\n100,CPU,0,0\n'):
            with self.assertRaises(CatalogSchemaError):
                read_history(io.StringIO(header+bad))

    def test_cross_group_collision_is_reported(self):
        a = item(100, 'A', '정품')
        b = item(200, 'B', '정품')
        a['bundleProductList'] = [item(100, '', '정품'), item(300, '', '벌크')]
        b['bundleProductList'] = [item(200, '', '정품'), item(300, '', '벌크')]
        result = compare_history(parse_catalog(source([a,b])), {})
        self.assertEqual(result['cross_group_variant_collisions'], [300])


    def test_merged_collection_audit_new_precedence_and_scope(self):
        new = observation('NEW', 1, range(1, 91), 180)
        best = observation('BEST', 1, range(51, 141), 180)
        provider = CaptureProvider()
        for obs in (new, best):
            provider.add(obs)
        preview = collect_category(CategorySpec('CPU', '112747', 1), provider)
        history = {51: ('NEW', '정품_100,000', '정품_100,000'),
                   140: ('BEST', '0', '정품_120,000'),
                   999: ('old', '정품_100,000', '정품_100,000')}
        report = compare_collection_history(preview, [new, best], history)
        self.assertEqual(report['counts']['products'], 140)
        self.assertEqual(report['counts']['matched_id'], 2)
        self.assertEqual(report['counts']['missing_id'], 138)
        self.assertEqual(report['counts'].get('name_changed', 0), 0)
        self.assertEqual(report['historical_latest_ids_not_collected'], 1)
        self.assertEqual(report['automatic_merges'], 0)
        self.assertTrue(report['details_truncated'])
        self.assertEqual(len(report['details']), 25)
        self.assertEqual(history[51][0], 'NEW')

    def test_merged_collection_rejects_wrong_observations(self):
        new = observation('NEW', 1, range(1, 91), 180)
        best = observation('BEST', 1, range(51, 141), 180)
        provider = CaptureProvider()
        for obs in (new, best):
            provider.add(obs)
        preview = collect_category(CategorySpec('CPU', '112747', 1), provider)
        for observations in ([best, new], [new], [new, best, best]):
            with self.assertRaises(CatalogSchemaError):
                compare_collection_history(preview, observations, {})
        changed = observation('BEST', 1, range(52, 142), 180)
        with self.assertRaisesRegex(CatalogSchemaError, 'rows differ'):
            compare_collection_history(preview, [new, changed], {})


    def test_change_dimensions_distinguish_reordering_and_price_only(self):
        old = shape('_정품_100,000|벌크_80,000')
        self.assertEqual(shape_changes(old, shape('_정품_120,000|벌크_90,000')), [])
        self.assertEqual(shape_changes(old, shape('벌크_80,000|_정품_100,000')),
                         ['option_order'])
        self.assertEqual(shape_changes(old, shape('정품_100,000|_벌크_80,000')),
                         ['rank_marker'])
        self.assertIn('hidden_slots', shape_changes(old, shape('_정품_100,000||벌크_80,000')))

    def test_pending_to_priced_and_label_change_reported(self):
        page = parse_catalog(source([item(100, 'CPU', '정품')]))
        report = compare_history(page, {100: ('CPU', '가격비교예정', '가격비교예정')})
        self.assertEqual(report['counts']['different_shape'], 1)
        self.assertEqual(report['shape_availability_transitions'], {'pending_to_priced': 1})
        self.assertEqual(report['shape_change_counts']['option_labels'], 1)
        self.assertNotIn('120,000', str(report['shape_examples']))
        self.assertEqual(report['shape_examples']['availability:pending_to_priced'][0]['id'], 100)

    def test_same_label_status_and_unit_changes(self):
        self.assertEqual(shape_changes(shape('정품_가격비교예정'),
                                       shape('정품_100,000')), ['option_status'])
        self.assertEqual(shape_changes(shape('16GB_1,000원/1GB_16,000'),
                                       shape('16GB_1,000원/1TB_16,000')), ['unit'])

    def test_shape_example_limits_and_source_counts(self):
        new = observation('NEW', 1, range(1, 91), 180)
        best = observation('BEST', 1, range(51, 141), 180)
        provider = CaptureProvider()
        for obs in (new, best):
            provider.add(obs)
        preview = collect_category(CategorySpec('CPU', '112747', 1), provider)
        history = {i: ('CPU', '가격비교예정', '가격비교예정') for i in range(1,141)}
        result = compare_collection_history(preview, [new,best], history, detail_limit=1)
        self.assertEqual(result['shape_differences_by_source'], {'BEST': 50, 'NEW': 90})
        self.assertEqual(result['shape_availability_transitions'], {'pending_to_priced': 140})
        self.assertEqual(len(result['shape_examples']['availability:pending_to_priced']), 3)
        self.assertEqual(len(result['details']), 1)


    def test_identity_audit_reports_same_bundle_without_merging(self):
        a = item(100, 'SSD', '1TB')
        b = item(200, 'SSD', '2TB')
        for p in (a, b):
            p['bundleProductList'] = [item(100, '', '1TB', rank=1),
                                      item(200, '', '2TB', rank=2)]
        products = parse_catalog(source([a,b])).products
        history = {100: ('SSD', '_1TB_120,000|_2TB_120,000', None),
                   200: ('SSD', '_1TB_120,000|_2TB_120,000', None)}
        result = audit_identity_groups(products, history)
        self.assertEqual(result['shared_member_count'], 2)
        self.assertEqual(result['connected_group_count'], 1)
        group = result['groups'][0]
        self.assertTrue(group['same_member_set'])
        self.assertTrue(group['same_current_csv_value'])
        self.assertEqual(group['identical_historical_name_and_latest_value_sets'], [[100,200]])
        self.assertEqual(result['automatic_merges'], 0)

    def test_identity_audit_reports_partial_overlap_and_missing_id(self):
        a = item(100, 'A', '1TB')
        b = item(200, 'B', '2TB')
        a['bundleProductList'] = [item(100, '', '1TB'), item(300, '', '4TB', rank=1)]
        b['bundleProductList'] = [item(200, '', '2TB'), item(300, '', '4TB', rank=2)]
        products = parse_catalog(source([a,b])).products
        history = {300: ('old', '0', '4TB_120,000')}
        result = audit_identity_groups(products, history)
        self.assertEqual(result['shared_member_count'], 1)
        self.assertFalse(result['groups'][0]['same_member_set'])
        self.assertEqual(result['groups'][0]['shared_child_field_differences'], {'300': ['rank']})
        self.assertEqual(len(result['missing_representative_candidates']), 2)
        self.assertEqual(result['groups'][0]['historical_latest_observed_ids'], [])
        self.assertEqual(result['automatic_merges'], 0)
