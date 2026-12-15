import json
import unittest

from danawa_request_diagnostics import rejection_profile
from danawa_catalog_collection import request_key
from danawa_rsc import CatalogSchemaError
from test_catalog_collection import request


class RequestDiagnosticsTests(unittest.TestCase):
    def test_valid_request_is_not_rejected(self):
        self.assertIsNone(rejection_profile(request()))

    def test_page_types_are_distinguished_without_relaxing_validation(self):
        req = request(page='2')
        with self.assertRaises(CatalogSchemaError):
            request_key(req)
        profile = rejection_profile(req)
        self.assertEqual(profile['reason'], 'page_key')
        self.assertEqual(profile['fields']['page'], {'type': 'str', 'value': '2'})

    def test_option_and_category_rejection(self):
        for req, reason in [(request(categoryCode=747), 'category_mapping'),
                            (request(addDelivery=None), 'options'),
                            (request(viewMethod='GRID'), 'view')]:
            self.assertEqual(rejection_profile(req)['reason'], reason)

    def test_filter_values_and_unknown_keys_are_not_disclosed(self):
        profile = rejection_profile(request(searchMaker='private-filter',
                                            private_key='private-value'))
        self.assertEqual(profile['reason'], 'filters')
        self.assertEqual(profile['active_filters'], ['searchMaker'])
        self.assertNotIn('private', json.dumps(profile))

    def test_auxiliary_request_shape(self):
        req = request()
        req['postData']['text'] = json.dumps([{'productCodeList': [12345678],
                                                'sortMethod': 'BEST'}])
        profile = rejection_profile(req)
        self.assertTrue(profile['has_product_code_list'])
        self.assertEqual(profile['fields']['page'], 'missing')
        self.assertNotIn('12345678', json.dumps(profile))
        req['postData']['text'] = '[["private"]]'
        profile = rejection_profile(req)
        self.assertEqual(profile['reason'], 'argument_shape')
        self.assertNotIn('private', json.dumps(profile))
