import csv
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from danawa_catalog_collection import CollectionPreview, PageKey
from danawa_history_update import merge_history, prepare_monthly_update, history_period, parse_history
from danawa_operational_preview import main, stage_category, stage_batch
from danawa_rsc import CatalogSchemaError
from danawa_browser_probe import ProbeStopped

OLD = 'Id,Name,2026-11-22 12:00:00,2026-11-23 12:00:00\r\n1,Old name,"12,000",0\r\n2,Unseen,0,"3,000"\r\n'
STAMP = '2026-12-17 12:00:00'
ROWS = (('1', 'Renamed', '_정품_13,000||해외구매_12,000'),
        ('3', 'New', '가격비교예정'))


class HistoryUpdateTests(unittest.TestCase):
    def test_append_preserves_old_cells_names_and_missing_sentinel(self):
        result, counts = merge_history(OLD, ROWS, STAMP)
        rows = list(csv.reader(StringIO(result)))
        self.assertEqual(rows[0], ['Id', 'Name', '2026-11-22 12:00:00',
                                    '2026-11-23 12:00:00', STAMP])
        by_id = {r[0]: r for r in rows[1:]}
        self.assertEqual(by_id['1'], ['1', 'Old name', '12,000', '0', ROWS[0][2]])
        self.assertEqual(by_id['2'], ['2', 'Unseen', '0', '3,000', '0'])
        self.assertEqual(by_id['3'], ['3', 'New', '0', '0', '가격비교예정'])
        self.assertEqual(counts, {'historical_rows': 2, 'observed_rows': 2,
                                 'existing_observed': 1, 'new_ids': 1,
                                 'unobserved_old_ids': 1, 'result_rows': 3,
                                 'history_columns_added': 1})

    def test_refuses_empty_duplicate_invalid_and_nonincreasing(self):
        for rows, stamp in (((), STAMP), (ROWS + ROWS, STAMP),
                            ((('1', 'Name', '0'),), STAMP),
                            ((('1', 'Name', '||'),), STAMP),
                            (ROWS, '2026-11-23 12:00:00')):
            with self.subTest(rows=rows, stamp=stamp):
                with self.assertRaises(CatalogSchemaError):
                    merge_history(OLD, rows, stamp)
        with self.assertRaises(CatalogSchemaError):
            merge_history(OLD + '1,duplicate,0,0\r\n', ROWS, STAMP)

    def test_operational_stage_never_writes_source_and_stops_on_denial(self):
        keys = (PageKey('112747', 'NEW', 1, 90), PageKey('112747', 'BEST', 1, 90))
        preview = CollectionPreview(ROWS, keys, 2, 0)
        report = {'category': 'CPU', 'best_page_cap': 4, 'history_written': False,
                  'unique_rows': 2, 'elapsed_seconds': 1.2}
        collect = Mock(return_value=(report, preview))
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'CPU.csv'
            path.write_bytes(OLD.encode('utf-8'))
            result = stage_category('CPU', permitted=True, collect=collect,
                                    history_dir=Path(folder), timestamp=STAMP)
            collect.assert_called_once_with(permitted=True, headless=True, category='CPU',
                                            best_pages=4, return_preview=True)
            self.assertTrue(result['staged_history_verified'])
            self.assertEqual(result['archive_month'], '2026-11')
            self.assertTrue(result['staged_archive_verified'])
            self.assertFalse(result['history_written'])
            self.assertEqual(path.read_bytes(), OLD.encode('utf-8'))
            self.assertEqual(list(Path(folder).iterdir()), [path])
            collect.reset_mock()
            collect.side_effect = ProbeStopped('HTTP 403: access refused')
            with self.assertRaises(ProbeStopped):
                stage_category('CPU', permitted=True, headless=False, collect=collect,
                               history_dir=Path(folder), timestamp=STAMP)
            collect.assert_called_once_with(permitted=True, headless=False, category='CPU',
                                            best_pages=4, return_preview=True)
            self.assertEqual(path.read_bytes(), OLD.encode('utf-8'))

    def test_permission_checked_before_collection(self):
        collect = Mock()
        with self.assertRaises(CatalogSchemaError):
            stage_category('CPU', collect=collect)
        collect.assert_not_called()

    def test_headed_cli_reports_phase_and_stops_without_fallback(self):
        def denied(**kwargs):
            kwargs['progress']('initial_navigation', 0.5)
            raise ProbeStopped('HTTP 403: access refused')

        log = StringIO()
        with patch('sys.argv', ['preview', '--headed', '--confirm-permitted']), \
                patch('danawa_operational_preview.current_timestamp', return_value=STAMP), \
                patch('danawa_operational_preview.preflight_category') as preflight, \
                patch('danawa_operational_preview.run_collection', side_effect=denied) as collect, \
                redirect_stderr(log):
            snapshot = preflight.return_value
            snapshot.category = 'CPU'
            snapshot.source_bytes = OLD.encode()
            snapshot.source_path.read_bytes.return_value = snapshot.source_bytes
            snapshot.archive_path = None
            self.assertEqual(main(), 2)
        collect.assert_called_once()
        self.assertIs(collect.call_args.kwargs['headless'], False)
        self.assertIn('initial_navigation', log.getvalue())
        self.assertIn('HTTP 403', log.getvalue())

    def test_monthly_plan_preserves_prior_month_and_refuses_mixed_history(self):
        active, archive, counts = prepare_monthly_update(OLD, ROWS, STAMP)
        self.assertEqual(archive, '2026-11')
        self.assertEqual(parse_history(active)[0], ['Id', 'Name', STAMP])
        self.assertEqual({r[0]: r[1:] for r in parse_history(active)[1:]},
                         {code: [name, price] for code, name, price in ROWS})
        self.assertEqual(counts['result_rows'], 2)
        active, archive, _ = prepare_monthly_update(OLD, ROWS, '2026-11-24 12:00:00')
        self.assertIsNone(archive)
        self.assertEqual(len(parse_history(active)[0]), 5)
        mixed = OLD.replace('2026-11-22', '2026-10-22')
        with self.assertRaises(CatalogSchemaError):
            history_period(mixed, STAMP)

    def test_archive_collision_stops_before_network(self):
        collect = Mock()
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'CPU.csv').write_bytes(OLD.encode('utf-8'))
            archive = root / 'Last_Data' / '2026-11' / 'CPU.csv'
            archive.parent.mkdir(parents=True)
            archive.write_bytes(b'untouched')
            with self.assertRaisesRegex(CatalogSchemaError, 'archive destination'):
                stage_category('CPU', permitted=True, collect=collect,
                               history_dir=root, timestamp=STAMP)
            collect.assert_not_called()
            self.assertEqual(archive.read_bytes(), b'untouched')

    def test_all_configured_repository_histories_offline(self):
        from datetime import timedelta
        from danawa_catalog_collection import read_categories
        from danawa_history_update import parse_date, DATE_FORMAT
        for name in read_categories('CrawlingCategory.csv'):
            with self.subTest(category=name):
                path = Path('crawl_data') / f'{name}.csv'
                original = path.read_bytes()
                source = original.decode('utf-8-sig')
                before = parse_history(source)
                timestamp = (parse_date(before[0][-1]) + timedelta(seconds=1)).strftime(DATE_FORMAT)
                first = before[1]
                observations = ((first[0], 'Synthetic name', '12,000'),)
                result, month, counts = prepare_monthly_update(source, observations, timestamp)
                self.assertEqual(counts['observed_rows'], 1)
                if month is None:
                    self.assertEqual(counts['result_rows'], len(before)-1)
                self.assertEqual(path.read_bytes(), original)


    def test_batch_preflight_all_sources_and_no_partial_publication(self):
        from danawa_catalog_collection import read_categories
        specs = read_categories('CrawlingCategory.csv')
        with TemporaryDirectory() as folder:
            root = Path(folder)
            original = OLD.encode('utf-8')
            for name in specs:
                (root / f'{name}.csv').write_bytes(original)
            def successful(**kwargs):
                spec = specs[kwargs['category']]
                keys = (PageKey(spec.category_id, 'NEW', 1, 90),
                        PageKey(spec.category_id, 'BEST', 1, 90))
                return ({'category': spec.name, 'best_page_cap': spec.best_page_cap,
                         'history_written': False, 'unique_rows': len(ROWS),
                         'elapsed_seconds': 1.0}, CollectionPreview(ROWS, keys, 2, 0))
            collect = Mock(side_effect=successful)
            report = stage_batch(permitted=True, headless=False, collect=collect,
                                 history_dir=root, timestamp=STAMP)
            self.assertEqual(report['categories_completed'], len(specs))
            self.assertEqual(report['staged_files'], len(specs)*2)
            self.assertEqual([c.kwargs['category'] for c in collect.call_args_list], list(specs))
            self.assertTrue(all(c.kwargs['headless'] is False for c in collect.call_args_list))
            self.assertEqual({p.name for p in root.iterdir()}, {f'{n}.csv' for n in specs})
            self.assertTrue(all(p.read_bytes() == original for p in root.iterdir()))

            collect.reset_mock()
            calls = []
            def fail_second(**kwargs):
                calls.append(kwargs['category'])
                if len(calls) == 2:
                    raise ProbeStopped('HTTP 403: access refused')
                return successful(**kwargs)
            collect.side_effect = fail_second
            with self.assertRaises(ProbeStopped):
                stage_batch(permitted=True, collect=collect, history_dir=root, timestamp=STAMP)
            self.assertEqual(calls, list(specs)[:2])
            self.assertTrue(all(c.kwargs['headless'] is True for c in collect.call_args_list))
            self.assertTrue(all(p.read_bytes() == original for p in root.iterdir()))

            collect.reset_mock()
            (root / f'{list(specs)[-1]}.csv').write_bytes(b'invalid')
            with self.assertRaises(CatalogSchemaError):
                stage_batch(permitted=True, collect=collect, history_dir=root, timestamp=STAMP)
            collect.assert_not_called()
