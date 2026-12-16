import copy
import json
import unittest

from danawa_rsc import CatalogSchemaError, parse_catalog, text
from danawa_rsc_csv import preview_rows


def item(code, name, label='', price=120000, unit=0, rank=0, visible=True, status=1):
    return dict(productCode=code, name={'full': name}, productBundleName=label,
                bundleName=label, price={'min': price, 'total': price + 3000},
                priceUnit={'number': unit, 'unitText': '1GB' if unit else ''},
                productStatus=status, productStatusName='가격비교예정' if status == 3 else '',
                isDefaultShow=visible, popularRank=rank, bundleProductList=[])


def source(products, page=1, size=30, count=None):
    count = len(products) if count is None else count
    pages = (count + size - 1) // size
    return ('0:{"a":"$@1"}\n1:' + json.dumps({'success': True, 'data': {
        'products': products, 'totalCount': count,
        'pagination': {'currentPage': page, 'listCount': size, 'totalCount': count,
                       'totalPages': pages, 'hasNextPage': page < pages,
                       'hasPrevPage': page > 1}}}, ensure_ascii=False) + '\n')


class CatalogTests(unittest.TestCase):
    def test_simple_price_and_status(self):
        normal = item(100, 'CPU', '정품')
        pending = item(101, 'Pending', price=0, status=3)
        page = parse_catalog(source([normal, pending]))
        self.assertEqual(preview_rows(page), (('100', 'CPU', '정품_120,000'),
                                             ('101', 'Pending', '가격비교예정')))

    def test_grouped_unit_price_keeps_representative_id(self):
        parent = item(100, 'RAM', '32GB', unit=3750)
        parent['bundleProductList'] = [item(101, '', '16GB', 80000, 5000, 2),
                                       item(100, '', '32GB', 120000, 3750, 1),
                                       item(102, '', '64GB', 200000, 3125, visible=False)]
        result = parse_catalog(source([parent]))
        self.assertEqual(len(result.products[0].variants), 3)
        self.assertEqual(preview_rows(result),
                         (('100', 'RAM', '_16GB_5,000원/1GB_80,000|_32GB_3,750원/1GB_120,000|'),))

    def test_page_90_and_partial_last_page(self):
        products = [item(i + 1, 'CPU') for i in range(8)]
        p = parse_catalog(source(products, page=8, size=90, count=638),
                          expected_page=8, expected_size=90)
        self.assertEqual((p.total_pages, len(p.products)), (8, 8))

    def test_reject_wrong_page_truncation_duplicate_and_bad_reference(self):
        p = item(100, 'CPU')
        for body, kwargs in [(source([p]), {'expected_page': 2}),
                             (source([p], count=2), {}),
                             (source([p, p]), {}),
                             (source([p]).replace('$@1', '$@2'), {})]:
            with self.subTest(body=body[:50], kwargs=kwargs):
                with self.assertRaises(CatalogSchemaError):
                    parse_catalog(body, **kwargs)

    def test_unknown_status_and_zero_price_do_not_become_zero_won(self):
        for p in (item(100, 'CPU', price=0), item(101, 'CPU', status=99)):
            with self.assertRaises(CatalogSchemaError):
                preview_rows(parse_catalog(source([p])))

    def test_encoding_repair_and_normal_unicode(self):
        original = '인텔 제온'
        garbled = ''.join(bytes([b]).decode('cp1252') if b not in (129, 141, 143, 144, 157)
                          else chr(b) for b in original.encode('utf8'))
        self.assertEqual(text(garbled, True), original)
        self.assertEqual(text(original, True), original)
        self.assertEqual(text('AMD', True), 'AMD')

    def test_missing_representative_variant(self):
        p = item(100, 'CPU')
        p['bundleProductList'] = [item(101, '', '정품')]
        with self.assertRaises(CatalogSchemaError):
            parse_catalog(source([p]))

    def test_false_success_and_extra_records(self):
        body = source([item(100, 'CPU')])
        with self.assertRaises(CatalogSchemaError):
            parse_catalog(body.replace('"success": true', '"success": false'))
        with self.assertRaises(CatalogSchemaError):
            parse_catalog(body + '2:{"other":true}\n')


    def test_unresolved_variant_encoding_reports_variant_id(self):
        parent = item(100, 'CPU', '정품')
        parent['bundleProductList'] = [
            item(100, '', '정품'),
            item(101, '', '\ufffd')]
        with self.assertRaisesRegex(CatalogSchemaError,
                                    r'product=101, field=bundleName, codepoints=U\+FFFD'):
            parse_catalog(source([parent]), repair_mojibake=True)

    def test_unpaired_surrogate_rejected(self):
        with self.assertRaisesRegex(CatalogSchemaError, 'U\\+D800'):
            text('\ud800', True)
