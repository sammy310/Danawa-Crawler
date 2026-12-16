import json
import tempfile
import unittest
from pathlib import Path

from danawa_catalog_collection import (
    CaptureProvider, CategorySpec, MissingObservation, PageKey, PageObservation,
    collect_category, inspect_plan, read_categories, request_key, OBSERVED_CODES,
)
from danawa_rsc import CatalogSchemaError, parse_catalog
from test_rsc_catalog import item, source


SPEC = CategorySpec('CPU', '112747', 2)


def observation(sort, page, codes, total, size=90):
    key = PageKey('112747', sort, page, size)
    return PageObservation(key, parse_catalog(source(
        [item(code, sort, '정품') for code in codes], page=page, size=size, count=total)))


def request(**changes):
    args = dict(categoryCode='747', sortMethod='BEST', page=2, listCount=90,
                viewMethod='LIST', zeroPriceYN='Y', addDelivery='N',
                bSearchOptionMultiCategoryYN='N', sCompanyCategoryYN='N')
    args.update(changes)
    return dict(method='POST', url='https://prod.danawa.com/list/?cate=112747',
                postData={'text': json.dumps([args])})


class CollectionTests(unittest.TestCase):
    def test_plan_new_first_cap_and_overlap(self):
        p = CaptureProvider()
        p.add(observation('NEW', 1, range(1, 91), 182))
        p.add(observation('BEST', 1, range(51, 141), 182))
        p.add(observation('BEST', 2, range(141, 231), 182))
        preview = collect_category(SPEC, p)
        self.assertEqual([(k.sort, k.page) for k in preview.requested_pages],
                         [('NEW', 1), ('BEST', 1), ('BEST', 2)])
        self.assertEqual((preview.raw_rows, len(preview.rows), preview.new_best_overlap),
                         (270, 230, 40))
        self.assertEqual(preview.rows[50][1], 'NEW')

    def test_missing_first_page_and_size_mismatch(self):
        p = CaptureProvider()
        p.add(observation('BEST', 2, range(31, 61), 100, size=30))
        report = inspect_plan(SPEC, p)
        self.assertFalse(report['best_tail_known'])
        self.assertFalse(report['ready_for_validation'])
        self.assertEqual(len(report['missing_known_pages']), 2)
        with self.assertRaises(MissingObservation):
            collect_category(SPEC, p)

    def test_missing_tail_and_natural_end(self):
        p = CaptureProvider()
        p.add(observation('NEW', 1, range(1, 91), 91))
        p.add(observation('BEST', 1, range(1, 91), 91))
        self.assertFalse(inspect_plan(SPEC, p)['ready_for_validation'])
        with self.assertRaises(MissingObservation):
            collect_category(SPEC, p)
        p.add(observation('BEST', 2, [91], 91))
        preview = collect_category(CategorySpec('CPU', '112747', 9), p)
        self.assertEqual(len(preview.rows), 91)

    def test_drift_and_duplicates_rejected(self):
        for tail in (observation('BEST', 2, [91, 92], 92),
                     observation('BEST', 2, [90], 91)):
            p = CaptureProvider()
            p.add(observation('NEW', 1, range(1, 91), 91))
            p.add(observation('BEST', 1, range(1, 91), 91))
            p.add(tail)
            with self.assertRaises(CatalogSchemaError):
                collect_category(SPEC, p)

    def test_conflicting_observation_not_overwritten(self):
        p = CaptureProvider()
        first = observation('NEW', 1, [1], 1)
        p.add(first)
        p.add(first)
        with self.assertRaises(CatalogSchemaError):
            p.add(observation('NEW', 1, [2], 1))
        self.assertEqual(p.fetch(first.key), first)

    def test_request_validation(self):
        self.assertEqual(request_key(request()), PageKey('112747', 'BEST', 2, 90))
        for req in (request(searchMaker='selected'), request(addDelivery='Y'),
                    request(categoryCode='752'), request(page=True),
                    {**request(), 'url': 'https://example.org/list/?cate=112747'}):
            with self.assertRaises(CatalogSchemaError):
                request_key(req)

    def test_har_request_response_binding_and_atomic_load(self):
        p = CaptureProvider()
        def entry(req):
            return {'request': req, 'response': {'status': 200, 'content': {
                'mimeType': 'text/x-component',
                'text': source([item(91, 'CPU')], page=2, size=90, count=91)}}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'capture.har'
            path.write_text(json.dumps({'log': {'entries': [
                entry(request()), entry(request(page=3))]}}), encoding='utf-8')
            with self.assertRaises(CatalogSchemaError):
                p.add_har(path)
            self.assertEqual(p.keys(), ())
            path.write_text(json.dumps({'log': {'entries': [entry(request())]}}), encoding='utf-8')
            p.add_har(path)
            self.assertEqual(p.keys(), (PageKey('112747', 'BEST', 2, 90),))

    def test_read_all_existing_categories(self):
        categories = read_categories('CrawlingCategory.csv')
        self.assertEqual(len(categories), 17)
        self.assertEqual(categories['CPU'].best_page_cap, 4)
        self.assertEqual(categories['Laptop'].best_page_cap, 30)


    def test_all_observed_category_requests_and_special_cases(self):
        configured = read_categories('CrawlingCategory.csv')
        expected = {
            '112747': '747', '112752': '752', '112753': '753',
            '112751': '751', '112760': '760', '112763': '763',
            '112777': '777', '11236855': '36855', '112775': '775',
            '112757': '757', '11252452': '52452', '11252453': '52453',
            '11252571': '52571', '11252451': '38749', '112782': '782',
            '112787': '787', '112758': '758',
        }
        self.assertEqual(OBSERVED_CODES, expected)
        self.assertEqual(set(expected), {s.category_id for s in configured.values()})
        for code, inner in expected.items():
            with self.subTest(category=code):
                flag = 'Y' if code == '11252452' else 'N'
                req = request(categoryCode=inner, bSearchOptionMultiCategoryYN=flag)
                req['url'] = 'https://prod.danawa.com/list/?cate=' + code
                self.assertEqual(request_key(req), PageKey(code, 'BEST', 2, 90))
                args = json.loads(req['postData']['text'])
                args[0]['bSearchOptionMultiCategoryYN'] = 'N' if flag == 'Y' else 'Y'
                req['postData']['text'] = json.dumps(args)
                with self.assertRaisesRegex(CatalogSchemaError, 'Captured options'):
                    request_key(req)
        headset = request(categoryCode='52451')
        headset['url'] = 'https://prod.danawa.com/list/?cate=11252451'
        with self.assertRaisesRegex(CatalogSchemaError, 'Category mapping'):
            request_key(headset)
