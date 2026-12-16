import base64
import unittest

from danawa_document_audit import document_entries, inspect_document

URL = 'https://prod.danawa.com/list/?cate=112747'


def entry(body, method='GET', status=200, mime='text/html', url=URL, encoding=None):
    content = {'text': body, 'mimeType': mime}
    if encoding:
        content['encoding'] = encoding
    return {'request': {'method': method, 'url': url},
            'response': {'status': status, 'content': content}}


class DocumentAuditTests(unittest.TestCase):
    def test_markup_and_structured_data_independent(self):
        html = '''<html><head><title>CPU</title>
        <script type="application/ld+json">{"@graph":[
        {"@type":"Product","url":"/info/?pcode=123","offers":{"price":120000}},
        {"@type":"ListItem","position":1}]}</script></head>
        <body><a href="/info/?pcode=123">CPU</a>
        <a href="/info/?pcode=123">duplicate</a><span>120,000원</span>
        <template><a href="/info/?pcode=456">hidden</a></template>
        <a hidden href="/info/?pcode=789">hidden</a>
        <a href="https://example.com/info/?pcode=999">foreign</a></body></html>'''
        result = inspect_document(html, URL)
        self.assertEqual(result['markup_product_link_ids'], 1)
        self.assertEqual(result['jsonld_products_with_offers'], 1)
        self.assertEqual(result['jsonld_list_items'], 1)
        self.assertEqual(result['currency_text_matches'], 1)
        self.assertFalse(result['price_contract_verified'])

    def test_framework_shell_does_not_prove_data(self):
        result = inspect_document('<script src="/_next/static/chunk.js"></script><div>Loading</div>', URL)
        self.assertTrue(result['next_framework_markers'])
        self.assertEqual(result['markup_product_link_ids'], 0)
        self.assertFalse(result['automation_permission_verified'])

    def test_document_entry_filter(self):
        har = {'log': {'entries': [
            entry('a', method='POST', mime='text/x-component'),
            entry('b', status=403),
            entry('c', url='https://prod.danawa.com/list/?cate=112752'),
            entry('d', mime='text/x-component'),
            entry('<html>valid</html>'),
            entry('e', url='https://example.com/list/?cate=112747'),
        ]}}
        self.assertEqual(list(document_entries(har, URL)), [(4, '<html>valid</html>')])

    def test_base64_document(self):
        html = '<title>상품</title>'
        encoded = base64.b64encode(html.encode()).decode()
        har = {'log': {'entries': [entry(encoded, encoding='base64')]}}
        self.assertEqual(list(document_entries(har, URL)), [(0, html)])

    def test_no_initial_document(self):
        har = {'log': {'entries': [entry('data', method='POST', mime='text/x-component')]}}
        self.assertEqual(list(document_entries(har, URL)), [])

    def test_invalid_jsonld_and_legacy_marker(self):
        html = '<script type="application/ld+json">bad</script><li id="productItem123">CPU</li>'
        result = inspect_document(html, URL)
        self.assertEqual(result['invalid_jsonld_scripts'], 1)
        self.assertEqual(result['legacy_product_nodes'], 1)


    def test_streamed_catalog_separate_from_visible_markup_and_ads(self):
        html = '''<div hidden id="S:2"><div class="dnw-product-list">
        <div class="dnw-catalog-item"><div class="dnw-product-list-item">
        <div class="dnw-product-info"><div data-testid="ProductListTitle">
        <a href="/info/?pcode=123">CPU</a></div></div>
        <ul><li><a href="/info/?pcode=123" aria-label="정품 120,000원">120,000원</a></li>
        <li><a href="/info/?pcode=124" aria-label="벌크 110,000원">110,000원</a></li></ul>
        </div></div>
        <div class="dnw-catalog-item"><div class="dnw-product-list-item">광고</div></div>
        <div class="dnw-catalog-item">unknown</div>
        </div><button data-state="active">인기상품순</button>
        <select aria-label="페이지당 아이템 개수"><option value="30">30개</option>
        <option value="60">60개</option><option value="90">90개</option></select></div>'''
        result = inspect_document(html, URL)
        self.assertEqual(result['markup_product_link_ids'], 0)
        self.assertEqual(result['catalog_item_wrappers'], 3)
        self.assertEqual(result['catalog_product_candidates'], 1)
        self.assertEqual(result['catalog_ad_candidates'], 1)
        self.assertEqual(result['catalog_unknown_wrappers'], 1)
        self.assertEqual(result['catalog_stream_fragment_products'], 1)
        self.assertEqual(result['catalog_unique_representative_ids'], 1)
        self.assertEqual(result['catalog_price_link_candidates'], 2)
        self.assertEqual(result['page_size_options'], [30, 60, 90])
        self.assertEqual(result['observed_active_sort'], 'BEST')
        self.assertFalse(result['price_contract_verified'])
