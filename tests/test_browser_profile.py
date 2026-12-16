import unittest
from unittest.mock import Mock
from danawa_browser_profile import BrowserProfile, select_metrics, live_document_counts, gc_checkpoint


class BrowserProfileTests(unittest.TestCase):
    def test_only_known_finite_nonnegative_metrics(self):
        self.assertEqual(select_metrics({'metrics': [
            {'name': 'Nodes', 'value': 500},
            {'name': 'JSHeapUsedSize', 'value': 1024},
            {'name': 'TaskDuration', 'value': 0.125},
            {'name': 'Frames', 'value': -1},
            {'name': 'Documents', 'value': float('nan')},
            {'name': 'JSEventListeners', 'value': True},
            {'name': 'unrecognized', 'value': 20},
        ]}), {'Nodes': 500, 'JSHeapUsedSize': 1024, 'TaskDuration': 0.125})

    def test_profile_uses_only_performance_commands(self):
        page = Mock()
        session = page.context.new_cdp_session.return_value
        session.send.side_effect = [{}, {'metrics': [{'name': 'Nodes', 'value': 42}]}]
        profile = BrowserProfile(page)
        self.assertEqual(profile.sample()['metrics'], {'Nodes': 42})
        self.assertEqual([call.args for call in session.send.call_args_list],
                         [('Performance.enable',), ('Performance.getMetrics',)])


    def test_gc_is_explicit_and_does_not_send_network_or_dom_commands(self):
        page = Mock()
        session = page.context.new_cdp_session.return_value
        profile = BrowserProfile(page)
        self.assertGreaterEqual(profile.collect_garbage(), 0)
        self.assertEqual([call.args for call in session.send.call_args_list],
                         [('Performance.enable',), ('HeapProfiler.collectGarbage',)])

    def test_live_document_counts_and_checkpoint_schedule(self):
        page = Mock()
        page.frames = [object(), object()]
        page.evaluate.return_value = {'main_document_elements': 100, 'main_document_iframes': 1}
        result = live_document_counts(page)
        self.assertEqual(result['counts'], {'main_document_elements': 100,
                                           'main_document_iframes': 1, 'playwright_frames': 2})
        page.evaluate.assert_called_once()
        self.assertEqual([n for n in range(1,13) if gc_checkpoint(n,3)], [3,6,9,12])
        self.assertFalse(any(gc_checkpoint(n,0) for n in range(1,31)))
