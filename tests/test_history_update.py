import csv
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from danawa_catalog_collection import CollectionPreview, PageKey
from danawa_history_update import merge_history
from danawa_operational_preview import stage_category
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
            self.assertFalse(result['history_written'])
            self.assertEqual(path.read_bytes(), OLD.encode('utf-8'))
            self.assertEqual(list(Path(folder).iterdir()), [path])
            collect.side_effect = ProbeStopped('HTTP 403: access refused')
            with self.assertRaises(ProbeStopped):
                stage_category('CPU', permitted=True, collect=collect,
                               history_dir=Path(folder), timestamp=STAMP)
            self.assertEqual(path.read_bytes(), OLD.encode('utf-8'))

    def test_permission_checked_before_collection(self):
        collect = Mock()
        with self.assertRaises(CatalogSchemaError):
            stage_category('CPU', collect=collect)
        collect.assert_not_called()
