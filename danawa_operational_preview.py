"""Read-only operational integration test with actual historical CSV input.

One explicitly selected configured category. No repository writes, issue updates,
artifacts, raw response logs or automatic fallback. Staged files are temporary.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from danawa_browser_collection import PREVIEW_SCOPES, run_collection
from danawa_browser_probe import ProbeStopped
from danawa_catalog_collection import read_categories
from danawa_history_update import merge_history, verify_history_append
from danawa_rsc import CatalogSchemaError, require


def stage_category(category, *, permitted=False, collect=run_collection,
                   history_dir=Path('crawl_data'), timestamp=None):
    require(permitted is True, 'Confirm permitted browser collection')
    require(category in PREVIEW_SCOPES, 'Unsupported category')
    spec = read_categories('CrawlingCategory.csv')[category]
    source_path = Path(history_dir) / f'{category}.csv'
    # Keep original bytes for mutation detection; utf-8-sig accepts legacy BOM.
    source_bytes = source_path.read_bytes()
    source = source_bytes.decode('utf-8-sig')
    timestamp = timestamp or datetime.now(ZoneInfo('Asia/Seoul')).strftime('%Y-%m-%d %H:%M:%S')
    report, preview = collect(permitted=True, headless=True, category=category,
                              best_pages=spec.best_page_cap, return_preview=True)
    require(report['category'] == category and
            report['best_page_cap'] == spec.best_page_cap and
            report['history_written'] is False and
            report['unique_rows'] == len(preview.rows),
            'Invalid completed collection report')
    # This path is deliberately not the legacy DataRefresh monthly rotation.
    # A separate, verified archive plan is needed before scheduled activation.
    merged, counts = merge_history(source, preview.rows, timestamp)
    observed = {code: (name, price) for code, name, price in preview.rows}
    with TemporaryDirectory(prefix='danawa-history-preview-') as staging:
        target = Path(staging) / f'{category}.csv'
        target.write_bytes(merged.encode('utf-8'))
        verify_history_append(source, target.read_bytes().decode('utf-8'), observed, timestamp)
    require(source_path.read_bytes() == source_bytes, 'Source history changed during preview')
    return {'category': category, 'best_page_cap': spec.best_page_cap,
            'collected_pages': len(preview.requested_pages),
            'collection_seconds': report['elapsed_seconds'],
            **counts, 'staged_history_verified': True, 'history_written': False,
            'production_ready': False}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--category', choices=tuple(PREVIEW_SCOPES), default='CPU')
    cli.add_argument('--confirm-permitted', action='store_true')
    args = cli.parse_args()
    if not args.confirm_permitted:
        cli.error('Confirm permitted automation before starting')
    try:
        result = stage_category(args.category, permitted=True)
    except ProbeStopped as exc:
        # ProbeStopped messages contain only the status and generic stop reason.
        print(f'Operational preview stopped: {exc}', file=sys.stderr)
        return 2
    except Exception as exc:
        # Public job logs must not contain request details or product records.
        print(f'Operational preview failed: {type(exc).__name__}', file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
