"""Inspect saved catalog HAR responses offline; optionally write preview CSV.

Never replays requests, copies headers, writes production data or calls APIs.
"""
import argparse
import base64
import csv
import json
import sys
from pathlib import Path

from danawa_rsc import CatalogSchemaError, parse_catalog
from danawa_rsc_csv import preview_rows

MAX_BYTES = 50 * 1024 * 1024


def load_capture(path):
    with Path(path).open('rb') as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('Capture too large')
    return data.decode('utf-8-sig')


def catalog_responses(har):
    for index, entry in enumerate(har['log']['entries']):
        response = entry.get('response', {})
        content = response.get('content', {})
        if response.get('status') != 200 or content.get('mimeType', '').split(';')[0] != 'text/x-component':
            continue
        body = content.get('text', '')
        if content.get('encoding') == 'base64':
            body = base64.b64decode(body, validate=True).decode('utf-8')
        # Other actions return reviews, ads and unrelated data.
        if '"products"' in body and '"pagination"' in body:
            yield index, body


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('capture')
    cli.add_argument('--response-text', action='store_true', help='Raw saved RSC response, rather than HAR')
    cli.add_argument('--repair-mojibake', action='store_true')
    cli.add_argument('--expected-page', type=int)
    cli.add_argument('--expected-size', type=int)
    cli.add_argument('--entry', type=int, help='Select a HAR entry if multiple catalog responses exist')
    cli.add_argument('--csv-preview', help='New standalone CSV, must not exist')
    args = cli.parse_args()
    try:
        raw = load_capture(args.capture)
        candidates = [(0, raw)] if args.response_text else list(catalog_responses(json.loads(raw)))
        if args.entry is not None:
            candidates = [(index, body) for index, body in candidates if index == args.entry]
        if len(candidates) != 1:
            raise CatalogSchemaError(f'Expected exactly one catalog response; found {len(candidates)}')
        index, body = candidates[0]
        page = parse_catalog(body, repair_mojibake=args.repair_mojibake,
                             expected_page=args.expected_page, expected_size=args.expected_size)
        rows = preview_rows(page)
        if args.csv_preview:
            dest = Path(args.csv_preview)
            if any(part.lower() == 'crawl_data' for part in dest.resolve().parts):
                raise CatalogSchemaError('Production history directory prohibited')
            with dest.open('x', encoding='utf-8', newline='') as handle:
                writer = csv.writer(handle)
                writer.writerow(['Id', 'Name', 'PreviewPrice'])
                writer.writerows(rows)
        print(json.dumps({'entry_index': index, 'page': page.page, 'page_size': page.page_size,
                          'total_count': page.total_count, 'total_pages': page.total_pages,
                          'products': len(page.products), 'preview_rows': len(rows),
                          'variants': sum(len(p.variants) for p in page.products),
                          'hidden_variants': sum(not v.visible for p in page.products for v in p.variants)},
                         ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        # Avoid printing potentially sensitive capture data in exception text.
        print(f'Preview failed: {str(exc) if isinstance(exc, CatalogSchemaError) else type(exc).__name__}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
