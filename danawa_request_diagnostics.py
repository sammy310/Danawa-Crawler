"""Sanitized request-shape diagnostics. Never changes request acceptance."""
import json

from danawa_catalog_collection import OBSERVED_CODES, request_key
from danawa_rsc import CatalogSchemaError

FIELDS = ('categoryCode', 'sortMethod', 'page', 'listCount', 'viewMethod',
          'zeroPriceYN', 'addDelivery', 'bSearchOptionMultiCategoryYN',
          'sCompanyCategoryYN')
FILTERS = ('searchMaker', 'searchBrand', 'searchAttributeValue',
           'priceRangeMinPrice', 'priceRangeMaxPrice', 'innerSearchKeyword',
           'innerDetailSearchKeyword', 'registerDateRange', 'sDiscountProductRate',
           'finderAttributeValue', 'bGamingNotebookFinderCategory')
ENUMS = ('NEW', 'BEST', 'LIST', 'Y', 'N', '$undefined', '') + tuple(sorted(set(OBSERVED_CODES.values())))
REASONS = {
    'Unexpected capture method': 'method',
    'Unexpected category URL': 'url',
    'Unexpected category query': 'query',
    'Invalid category ID': 'category_id',
    'Invalid captured action arguments': 'invalid_json',
    'Unexpected captured action arguments': 'argument_shape',
    'Unsupported captured page key': 'page_key',
    'Unexpected captured view': 'view',
    'Category mapping not yet verified': 'category_mapping',
    'Filtered capture is not a baseline observation': 'filters',
    'Captured options differ from baseline': 'options',
}


def safe_value(value):
    if value is None:
        return 'null'
    if type(value) is bool:
        return 'boolean'
    if type(value) is int:
        return {'type': 'int', 'value': value} if 0 <= value <= 10000 else 'int:other'
    if isinstance(value, str):
        if value in ENUMS or value in ('1', '2', '30', '60', '90'):
            return {'type': 'str', 'value': value}
        return 'str:other'
    return 'array' if isinstance(value, list) else 'object' if isinstance(value, dict) else 'other'


def rejection_profile(request):
    try:
        request_key(request)
    except CatalogSchemaError as exc:
        reason = REASONS.get(str(exc), 'other_schema_error')
    except (ValueError, TypeError, AttributeError):
        reason = 'invalid_request'
    else:
        return None
    out = {'reason': reason}
    try:
        raw = request['postData']['text']
        if not isinstance(raw, str) or len(raw) > 1024 * 1024:
            return out
        args = json.loads(raw)
    except (ValueError, KeyError, TypeError):
        return out
    if not isinstance(args, list):
        out['argument_shape'] = safe_value(args)
        return out
    out['argument_count'] = min(len(args), 1000)
    out['argument_types'] = [type(value).__name__ for value in args[:4]]
    if len(args) != 1 or not isinstance(args[0], dict):
        return out
    node = args[0]
    # Report only fixed known keys; never emit raw strings, search terms,
    # product code lists, unknown field names, headers, or session values.
    out['fields'] = {key: safe_value(node[key]) if key in node else 'missing'
                     for key in FIELDS}
    out['active_filters'] = [key for key in FILTERS
                             if node.get(key) not in (None, '', '$undefined')]
    out['has_product_code_list'] = 'productCodeList' in node
    return out
