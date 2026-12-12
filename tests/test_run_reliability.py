import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from danawa_crawler import DanawaCrawler, STR_NAME
from danawa_incidents import MARKER, TITLE, report_incident


class SchedulingTests(unittest.TestCase):
    def crawler(self):
        crawler = DanawaCrawler.__new__(DanawaCrawler)
        crawler.crawlingCategory = [{STR_NAME: x} for x in ('CPU', 'RAM', 'VGA', 'SSD')]
        return crawler

    def test_initial_access_refusal_skips_all_remaining(self):
        crawler = self.crawler()
        crawler.CrawlingCategoryHttp = Mock(return_value=('CPU', 'UPSTREAM_STOP: HTTP 403'))
        with patch('danawa_crawler.Pool') as pool:
            crawler.StartCrawling()
        pool.assert_not_called()
        crawler.CrawlingCategoryHttp.assert_called_once()
        self.assertEqual(crawler.errorList, ['CPU', 'RAM', 'VGA', 'SSD'])
        self.assertEqual(crawler.skippedCategoryNames, ['RAM', 'VGA', 'SSD'])
        self.assertEqual(crawler.successfulCategoryNames, [])

    def test_batch_refusal_preserves_completed_categories(self):
        crawler = self.crawler()
        crawler.CrawlingCategoryHttp = Mock(return_value=('CPU', None))
        with patch('danawa_crawler.Pool') as pool:
            worker = pool.return_value.__enter__.return_value
            worker.map.return_value = [('RAM', 'UPSTREAM_STOP: HTTP 429'), ('VGA', None)]
            crawler.StartCrawling()
            worker.map.assert_called_once()
        self.assertEqual(crawler.successfulCategoryNames, ['CPU', 'VGA'])
        self.assertEqual(crawler.errorList, ['RAM', 'SSD'])
        self.assertEqual(crawler.skippedCategoryNames, ['SSD'])


class IncidentTests(unittest.TestCase):
    def setUp(self):
        self.repo = Mock()
        self.repo.get_issues.return_value = []

    def report(self, failed, skipped=(), key='123:1'):
        report_incident(self.repo, failed, skipped, 'HTTP 403' if failed else None,
                        '2026-12-13T09:00:00+09:00', key, 'https://github.com/example/run')

    def test_create_then_update_without_double_count(self):
        self.report(['CPU', 'RAM'], ['RAM'])
        args = self.repo.create_issue.call_args.kwargs
        self.assertEqual(args['title'], TITLE)
        self.assertIn('Failed runs: 1', args['body'])
        self.assertIn('Not attempted: RAM', args['body'])
        issue = Mock(number=33, title=TITLE, body=args['body'], pull_request=None,
                     user=SimpleNamespace(login='github-actions[bot]'))
        self.repo.get_issues.return_value = [issue]
        self.report(['CPU'], key='123:1')
        self.assertIn('Failed runs: 1', issue.edit.call_args.kwargs['body'])
        self.report(['CPU'], key='124:1')
        self.assertIn('Failed runs: 2', issue.edit.call_args.kwargs['body'])
        self.repo.create_issue.assert_called_once()
        self.report([])
        issue.edit.assert_called_with(state='closed')

    def test_old_unmanaged_issues_are_not_closed(self):
        old = Mock(number=32, title='Crawling Error - 2026-12-12',
                   body='- CPU', pull_request=None)
        self.repo.get_issues.return_value = [old]
        self.report([])
        old.edit.assert_not_called()
