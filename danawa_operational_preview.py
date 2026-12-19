"""Read-only operational integration test with actual historical CSV input.

One explicitly selected category or the entire configured batch. No repository writes, issue updates,
artifacts, raw response logs or automatic fallback. Staged files are temporary.
"""
import argparse
from dataclasses import dataclass
from datetime import datetime
from functools import partial
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from danawa_browser_collection import PREVIEW_SCOPES, run_collection
from danawa_browser_probe import ProbeStopped
from danawa_catalog_collection import read_categories
from danawa_history_update import (history_period, prepare_monthly_update,
                                   verify_monthly_update, validated_observations)
from danawa_rsc import CatalogSchemaError, require


@dataclass(frozen=True)
class HistoryInput:
    category: str
    cap: int
    source_path: Path
    source_bytes: bytes
    archive_month: str | None
    archive_path: Path | None


def current_timestamp():
    return datetime.now(ZoneInfo('Asia/Seoul')).strftime('%Y-%m-%d %H:%M:%S')


def preflight_category(category, *, history_dir, timestamp):
    require(category in PREVIEW_SCOPES, 'Unsupported category')
    spec = read_categories('CrawlingCategory.csv')[category]
    source_path = Path(history_dir) / f'{category}.csv'
    source_bytes = source_path.read_bytes()
    archive_month = history_period(source_bytes.decode('utf-8-sig'), timestamp)
    archive_path = (Path(history_dir) / 'Last_Data' / archive_month / source_path.name
                    if archive_month is not None else None)
    require(archive_path is None or not archive_path.exists(),
            'Monthly archive destination already exists')
    return HistoryInput(category, spec.best_page_cap, source_path, source_bytes,
                        archive_month, archive_path)


def verify_source(snapshot):
    require(snapshot.source_path.read_bytes() == snapshot.source_bytes,
            'Source history changed during preview')
    require(snapshot.archive_path is None or not snapshot.archive_path.exists(),
            'Monthly archive destination changed during preview')


def stage_verified_category(snapshot, *, collect, timestamp, staging, headless):
    verify_source(snapshot)
    category = snapshot.category
    source_bytes = snapshot.source_bytes
    source = source_bytes.decode('utf-8-sig')
    archive_month = snapshot.archive_month
    report, preview = collect(permitted=True, headless=headless, category=category,
                              best_pages=snapshot.cap, return_preview=True)
    require(report['category'] == category and
            report['best_page_cap'] == snapshot.cap and
            report['history_written'] is False and
            report['unique_rows'] == len(preview.rows),
            'Invalid completed collection report')
    merged, month, counts = prepare_monthly_update(source, preview.rows, timestamp)
    require(month == archive_month, 'Monthly archive plan changed')
    observed = validated_observations(preview.rows)
    target = Path(staging) / f'{category}.csv'
    require(not target.exists(), 'Duplicate staged category')
    target.write_bytes(merged.encode('utf-8'))
    verify_monthly_update(source, target.read_bytes().decode('utf-8'),
                          observed, timestamp, archive_month)
    if archive_month is not None:
        archive = Path(staging) / 'Last_Data' / archive_month / target.name
        archive.parent.mkdir(parents=True, exist_ok=True)
        require(not archive.exists(), 'Duplicate staged archive')
        archive.write_bytes(source_bytes)
        require(archive.read_bytes() == source_bytes, 'Staged archive bytes changed')
    verify_source(snapshot)
    return {'category': category, 'best_page_cap': snapshot.cap,
            'collected_pages': len(preview.requested_pages),
            'collection_seconds': report['elapsed_seconds'],
            **counts, 'archive_month': archive_month,
            'staged_archive_verified': archive_month is not None,
            'staged_history_verified': True, 'history_written': False,
            'production_ready': False}



def stage_category(category, *, permitted=False, headless=True, collect=run_collection,
                   history_dir=Path('crawl_data'), timestamp=None):
    require(permitted is True, 'Confirm permitted browser collection')
    timestamp = timestamp or current_timestamp()
    snapshot = preflight_category(category, history_dir=history_dir, timestamp=timestamp)
    with TemporaryDirectory(prefix='danawa-history-preview-') as staging:
        return stage_verified_category(snapshot, collect=collect, timestamp=timestamp,
                                       staging=staging, headless=headless)


def stage_batch(*, permitted=False, headless=True, collect=run_collection,
                history_dir=Path('crawl_data'), timestamp=None, progress=None):
    """Full configured run, temporary files only, stop on the first failure."""
    require(permitted is True, 'Confirm permitted browser collection')
    timestamp = timestamp or current_timestamp()
    categories = tuple(read_categories('CrawlingCategory.csv'))
    # Validate every destination before the first network operation.
    snapshots = [preflight_category(name, history_dir=history_dir, timestamp=timestamp)
                 for name in categories]
    reports = []
    with TemporaryDirectory(prefix='danawa-batch-preview-') as staging:
        for snapshot in snapshots:
            if progress is not None:
                progress(snapshot.category)
            reports.append(stage_verified_category(snapshot, collect=collect, headless=headless,
                                                   timestamp=timestamp, staging=staging))
        for snapshot in snapshots:
            verify_source(snapshot)
        expected = {f'{s.category}.csv' for s in snapshots}
        expected.update(f'Last_Data/{s.archive_month}/{s.category}.csv'
                        for s in snapshots if s.archive_month is not None)
        actual = {p.relative_to(staging).as_posix() for p in Path(staging).rglob('*') if p.is_file()}
        require(actual == expected, 'Unexpected staged file set')
    return {'categories': reports, 'categories_completed': len(reports),
            'categories_configured': len(categories), 'staged_files': len(actual),
            'history_written': False, 'production_ready': False}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument('--category', choices=tuple(PREVIEW_SCOPES), default='CPU')
    group.add_argument('--all-categories', action='store_true')
    cli.add_argument('--headed', action='store_true',
                     help='Launch Chromium with a display (use xvfb-run on Linux CI)')
    cli.add_argument('--confirm-permitted', action='store_true')
    args = cli.parse_args()
    if not args.confirm_permitted:
        cli.error('Confirm permitted automation before starting')
    mode = 'headed' if args.headed else 'headless'
    print(f'Chromium mode: {mode}', file=sys.stderr, flush=True)
    try:
        if args.all_categories:
            result = stage_batch(permitted=True, headless=not args.headed, progress=lambda name: print(
                f'Preview category: {name}', file=sys.stderr, flush=True))
        else:
            # Report the last browser phase even if the first navigation is refused.
            collect = partial(run_collection, progress=lambda name, seconds: print(
                f'Phase: {name} ({seconds:.3f}s)', file=sys.stderr, flush=True))
            result = stage_category(args.category, permitted=True, headless=not args.headed,
                                    collect=collect)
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
