import unittest
from unittest.mock import Mock
from danawa_browser_profile import BrowserProfile, select_metrics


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
