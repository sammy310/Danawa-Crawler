import json
import tempfile
import unittest
from pathlib import Path

from danawa_catalog_collection import OBSERVED_CODES, CategorySpec, request_key
from danawa_category_discovery import inspect_captures
from danawa_rsc import CatalogSchemaError
from test_rsc_catalog import item, source


CATEGORIES = {'CPU': CategorySpec('CPU', '112747', 4),
              'VGA': CategorySpec('VGA', '112753', 10),
              'Synthetic': CategorySpec('Synthetic', '999001', 3)}


def entry(outer='999001', inner='99901', sort='NEW', **changes):
    args = dict(categoryCode=inner, sortMethod=sort, page=1, listCount=30,
                viewMethod='LIST', zeroPriceYN='Y', addDelivery='N',
                bSearchOptionMultiCategoryYN='N', sCompanyCategoryYN='N')
    args.update(changes)
    return {'request': {'method': 'POST',
                        'url': 'https://prod.danawa.com/list/?cate=' + outer,
                        'postData': {'text': json.dumps([args])}},
            'response': {'status': 200, 'content': {'mimeType': 'text/x-component',
                         'text': source([item(100, 'Product')])}}}


class CategoryDiscoveryTests(unittest.TestCase):
    def scan(self, *entries):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'capture.har'
            path.write_text(json.dumps({'log': {'entries': entries}}), encoding='utf-8')
            return inspect_captures([path], CATEGORIES)

    def test_inventory_without_capture(self):
        result = inspect_captures([], CATEGORIES)
        self.assertEqual(result['reviewed_mapping_count'], 2)
        self.assertEqual(result['unobserved_count'], 1)
        self.assertFalse(result['registry_written'])

    def test_candidate_is_validated_but_never_registered(self):
        before = dict(OBSERVED_CODES)
        result = self.scan(entry(), entry(sort='BEST'))
        candidate = result['categories'][2]
        self.assertEqual(candidate['mapping_status'], 'candidate_mapping')
        self.assertEqual(candidate['internal_code'], '99901')
        self.assertEqual(candidate['observed_sorts'], ['BEST', 'NEW'])
        self.assertEqual(len(candidate['observations']), 2)
        self.assertEqual(OBSERVED_CODES, before)
        with self.assertRaises(CatalogSchemaError):
            request_key(entry()['request'])
        self.assertFalse(result['production_ready'])

    def test_conflicting_known_and_candidate_codes(self):
        for entries in ([entry('112747', '999')], [entry(), entry(inner='999')]):
            with self.assertRaisesRegex(CatalogSchemaError, 'Conflicting category mapping'):
                self.scan(*entries)

    def test_unknown_category_filtered_or_wrong_page_rejected(self):
        for e in (entry('112999'), entry(searchMaker='selected'), entry(page=2),
                  entry(listCount=90), entry(inner='not-a-code')):
            with self.assertRaises(CatalogSchemaError):
                self.scan(e)

    def test_non_catalog_only_capture_rejected(self):
        e = entry()
        e['response']['status'] = 403
        with self.assertRaisesRegex(CatalogSchemaError, 'No catalog response'):
            self.scan(e)


    def test_reviewed_vga_new_first_and_second_page(self):
        first = entry('112753', '753')
        first['response']['content']['text'] = source(
            [item(i, 'VGA') for i in range(1, 31)], count=31)
        second = entry('112753', '753', page=2)
        second['response']['content']['text'] = source(
            [item(31, 'VGA')], page=2, count=31)
        result = self.scan(first, second)
        vga = result['categories'][1]
        self.assertEqual(vga['mapping_status'], 'reviewed_mapping')
        self.assertEqual(vga['observed_sorts'], ['NEW'])
        self.assertEqual([(r['page'], r['products']) for r in vga['observations']],
                         [(1, 30), (2, 1)])
        self.assertEqual(result['candidate_mapping_count'], 0)
        self.assertFalse(result['production_ready'])


    def test_speaker_observed_multi_category_is_not_a_global_relaxation(self):
        categories = {'Speaker': CategorySpec('Speaker', '11252452', 20)}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'capture.har'
            good = entry('11252452', '52452', bSearchOptionMultiCategoryYN='Y')
            path.write_text(json.dumps({'log': {'entries': [good]}}), encoding='utf-8')
            result = inspect_captures([path], categories)
            self.assertEqual(result['categories'][0]['multi_category_baseline'], 'Y')
            self.assertEqual(result['categories'][0]['observations'][0]['products'], 1)
            for bad in (entry('11252452', '52452'),
                        entry('11252452', '52452', bSearchOptionMultiCategoryYN='Y',
                              searchMaker='selected')):
                path.write_text(json.dumps({'log': {'entries': [bad]}}), encoding='utf-8')
                with self.assertRaises(CatalogSchemaError):
                    inspect_captures([path], categories)
