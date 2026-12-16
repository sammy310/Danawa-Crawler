"""Read-only category contract inventory from saved HAR files.

Never sends requests, changes the reviewed registry, or writes price history.
A captured internal code is a candidate, not authorization or production readiness.
"""
import argparse
import json
import re
import sys
from collections import defaultdict

from danawa_catalog_collection import (OBSERVED_CODES, MULTI_CATEGORY_BASELINE,
                                       category_id, read_categories,
                                       request_key)
from danawa_rsc import CatalogSchemaError, parse_catalog, require
from danawa_rsc_csv import preview_rows
from danawa_rsc_preview import catalog_responses, load_capture


def inspect_captures(paths, categories, *, repair_mojibake=False):
    by_code = {spec.category_id: spec for spec in categories.values()}
    mappings = dict(OBSERVED_CODES)
    observations = defaultdict(list)
    file_count = 0
    for path in paths:
        file_count += 1
        har = json.loads(load_capture(path))
        entries = har['log']['entries']
        count = 0
        for index, body in catalog_responses(har):
            request = entries[index]['request']
            code = category_id(request.get('url', ''))
            require(code in by_code, 'Capture category not in configured inventory')
            try:
                args = json.loads(request['postData']['text'])
            except (KeyError, TypeError, ValueError) as exc:
                raise CatalogSchemaError('Invalid captured action arguments') from exc
            require(isinstance(args, list) and len(args) == 1 and
                    isinstance(args[0], dict), 'Unexpected captured action arguments')
            inner = args[0].get('categoryCode')
            require(isinstance(inner, str) and re.fullmatch('[1-9][0-9]*', inner),
                    'Invalid captured internal category code')
            require(code not in mappings or mappings[code] == inner,
                    'Conflicting category mapping in capture')
            # Validate the same existing request contract and decoded response
            # with this candidate, without modifying the global registry.
            key = request_key(request, category_codes={code: inner})
            page = parse_catalog(body, repair_mojibake=repair_mojibake,
                                 expected_page=key.page, expected_size=key.size)
            require(page.total_count > 0 and bool(page.products),
                    'Empty catalog observation')
            rows = preview_rows(page)
            mappings[code] = inner
            observations[code].append({
                'sort': key.sort, 'page': key.page, 'size': key.size,
                'products': len(rows), 'total_count': page.total_count,
                'total_pages': page.total_pages,
                'variants': sum(len(p.variants) for p in page.products),
                'hidden_variants': sum(not v.visible for p in page.products for v in p.variants),
            })
            count += 1
        require(count > 0, f'No catalog response in capture number {file_count}')
    inventory = []
    for spec in categories.values():
        code = spec.category_id
        evidence = observations[code]
        status = ('reviewed_mapping' if code in OBSERVED_CODES else
                  'candidate_mapping' if evidence else 'unobserved')
        inventory.append({'category': spec.name, 'category_id': code,
                          'internal_code': mappings.get(code),
                          'configured_best_page_cap': spec.best_page_cap,
                          'mapping_status': status,
                          'multi_category_baseline': MULTI_CATEGORY_BASELINE.get(code, 'N'),
                          'observations': evidence,
                          'observed_sorts': sorted({r['sort'] for r in evidence})})
    return {'capture_count': file_count, 'category_count': len(inventory),
            'reviewed_mapping_count': sum(r['mapping_status'] == 'reviewed_mapping'
                                         for r in inventory),
            'candidate_mapping_count': sum(r['mapping_status'] == 'candidate_mapping'
                                          for r in inventory),
            'unobserved_count': sum(r['mapping_status'] == 'unobserved' for r in inventory),
            'categories': inventory, 'registry_written': False,
            'history_written': False, 'production_ready': False}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('captures', nargs='*', help='Saved sanitized HAR files')
    cli.add_argument('--config', default='CrawlingCategory.csv')
    cli.add_argument('--repair-mojibake', action='store_true')
    args = cli.parse_args()
    try:
        result = inspect_captures(args.captures, read_categories(args.config),
                                  repair_mojibake=args.repair_mojibake)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f'Discovery failed: {str(exc) if isinstance(exc, CatalogSchemaError) else type(exc).__name__}',
              file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
