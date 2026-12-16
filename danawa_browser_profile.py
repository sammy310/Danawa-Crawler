"""Opt-in count-only Chromium metrics; no request interception or replay."""
import math
from time import monotonic

METRICS = frozenset({
    'Documents', 'Frames', 'Nodes', 'JSEventListeners', 'JSHeapUsedSize',
    'JSHeapTotalSize', 'LayoutCount', 'RecalcStyleCount', 'LayoutDuration',
    'RecalcStyleDuration', 'ScriptDuration', 'TaskDuration',
})


def select_metrics(payload):
    result = {}
    for entry in payload.get('metrics', []):
        name, value = entry.get('name'), entry.get('value')
        if (name in METRICS and type(value) in (int, float)
                and math.isfinite(value) and value >= 0):
            result[name] = value
    return result


class BrowserProfile:
    """Read CDP metrics after verified actions; no page modifications."""
    def __init__(self, page):
        self.session = page.context.new_cdp_session(page)
        self.session.send('Performance.enable')

    def sample(self):
        started = monotonic()
        metrics = select_metrics(self.session.send('Performance.getMetrics'))
        return {'metrics': metrics, 'sample_seconds': round(monotonic() - started, 6)}
