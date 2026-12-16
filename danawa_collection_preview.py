"""Inspect or validate an offline category collection without writing prices."""
import argparse
import json
import sys
from dataclasses import asdict

from danawa_catalog_collection import CaptureProvider, collect_category, inspect_plan, read_categories
from danawa_rsc import CatalogSchemaError


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('captures', nargs='+')
    cli.add_argument('--categories', default='CrawlingCategory.csv')
    cli.add_argument('--category', required=True)
    cli.add_argument('--repair-mojibake', action='store_true')
    cli.add_argument('--validate-complete', action='store_true',
                     help='Require all pages and validate the complete in-memory preview')
    args = cli.parse_args()
    try:
        categories = read_categories(args.categories)
        spec = categories[args.category]
        provider = CaptureProvider()
        for path in args.captures:
            provider.add_har(path, repair_mojibake=args.repair_mojibake)
        report = inspect_plan(spec, provider)
        report['available_pages'] = [asdict(k) for k in provider.keys() if k.category_id == spec.category_id]
        if args.validate_complete:
            preview = collect_category(spec, provider)
            report['validated'] = True
            report['raw_rows'] = preview.raw_rows
            report['unique_rows'] = len(preview.rows)
            report['new_best_overlap'] = preview.new_best_overlap
        else:
            report['validated'] = False
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f'Collection preview failed: {str(exc) if isinstance(exc, CatalogSchemaError) else type(exc).__name__}',
              file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
