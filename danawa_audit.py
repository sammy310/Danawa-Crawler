"""Offline contract audit for user-captured public browser observations.

No network requests, replay, authentication, cookie processing, or CSV writes.
Only structural differences and counts are printed, never captured field values.
"""
import argparse
import json
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from danawa_contracts import STATIC_PRODUCT_LIST_CONTRACTS
from danawa_http import DanawaHttpClient, PRODUCT_LIST_ENDPOINT
from danawa_http_static import DanawaStaticHttpClient

MAX_INPUT = 50 * 1024 * 1024


def load_text(path):
    with Path(path).open('rb') as source:
        data = source.read(MAX_INPUT + 1)
    if len(data) > MAX_INPUT:
        raise ValueError('Capture exceeds 50 MiB')
    return data.decode('utf-8-sig')


def compare_fields(expected, observed):
    common = expected.keys() & observed.keys()
    return {
        'expected_count': len(expected),
        'observed_count': len(observed),
        'missing_known_fields': sorted(expected.keys() - observed.keys()),
        'additional_field_count': len(observed.keys() - expected.keys()),
        'changed_known_fields': sorted(key for key in common if expected[key] != observed[key]),
    }


def audit_html(source, category):
    client = DanawaHttpClient()
    contract = STATIC_PRODUCT_LIST_CONTRACTS[category]
    expected = DanawaStaticHttpClient().BuildStaticProductListFields(
        contract['fields'], 'NEW', 1)
    result = {'complete_legacy_bootstrap': client.IsCompleteBootstrapShell(source)}
    try:
        bootstrap = client.ParseBootstrap(source)
        current = client.BuildProductListFields(bootstrap, 'NEW', 1)
        result['bootstrap_fields'] = compare_fields(expected, current)
    except Exception:
        # Parser exception text may include values from the captured page.
        result['bootstrap_fields'] = None
    try:
        products = client.ParseProductListHtml(source)
        result['legacy_parser_product_count'] = len(products)
    except Exception:
        result['legacy_parser_product_count'] = None
    return result


def form_fields(request):
    data = request.get('postData') or {}
    if data.get('mimeType', '').split(';')[0].strip().lower() != 'application/x-www-form-urlencoded':
        return None
    if isinstance(data.get('params'), list) and data['params']:
        pairs = [(p.get('name'), p.get('value', '')) for p in data['params']]
    elif isinstance(data.get('text'), str):
        pairs = parse_qsl(data['text'], keep_blank_values=True, max_num_fields=1000)
    else:
        return None
    if any(not isinstance(k, str) or not isinstance(v, str) for k, v in pairs):
        return None
    if len({k for k, _ in pairs}) != len(pairs):
        return None  # Do not silently collapse repeated form fields.
    return dict(pairs)


def audit_har(har, category):
    contract = STATIC_PRODUCT_LIST_CONTRACTS[category]
    expected_host = urlsplit(PRODUCT_LIST_ENDPOINT).hostname
    expected_path = urlsplit(PRODUCT_LIST_ENDPOINT).path
    results = []
    for index, entry in enumerate(har.get('log', {}).get('entries', [])):
        request = entry.get('request', {})
        if request.get('method', '').upper() != 'POST':
            continue
        url = urlsplit(request.get('url', ''))
        if url.scheme != 'https' or url.hostname != expected_host:
            continue
        fields = form_fields(request)
        legacy_path = url.path == expected_path
        # Report known endpoint observations and structurally similar browser
        # requests. Never follow or replay any captured URL.
        similar = fields is not None and {'sortMethod', 'listCategoryCode'} <= fields.keys()
        if not legacy_path and not similar:
            continue
        # Never display arbitrary URL components from the capture.
        result = {
            'entry_index': index,
            'legacy_endpoint_matches': legacy_path,
            'status': entry.get('response', {}).get('status'),
            'form_available': fields is not None,
        }
        if fields is not None:
            same_category = fields.get('listCategoryCode') == contract['fields']['listCategoryCode']
            result['category_matches'] = same_category
            sort = fields.get('sortMethod')
            page = fields.get('page')
            valid_sort = sort in ('NEW', 'BEST')
            valid_page = isinstance(page, str) and page.isascii() and page.isdigit() and len(page) <= 6
            if same_category and valid_sort and valid_page:
                expected = DanawaStaticHttpClient().BuildStaticProductListFields(
                    contract['fields'], sort, int(page))
                result['fields'] = compare_fields(expected, fields)
        results.append(result)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--category', choices=sorted(STATIC_PRODUCT_LIST_CONTRACTS), default='CPU')
    parser.add_argument('--html', help='Locally saved public category HTML or product-list response')
    parser.add_argument('--har', help='Locally exported sanitized browser HAR')
    args = parser.parse_args()
    if not (args.html or args.har):
        parser.error('Provide --html and/or --har')
    result = {'category': args.category}
    try:
        if args.html:
            result['html'] = audit_html(load_text(args.html), args.category)
        if args.har:
            result['har'] = audit_har(json.loads(load_text(args.har)), args.category)
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        parser.exit(2, 'Unable to read capture: verify file format and size.\n')
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
