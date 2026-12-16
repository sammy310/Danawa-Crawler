"""Opt-in Chromium resource diagnostics; no request interception or replay."""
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
    """Read CDP metrics and optionally request ordinary V8 garbage collection."""
    def __init__(self, page):
        self.session = page.context.new_cdp_session(page)
        self.session.send('Performance.enable')

    def sample(self):
        started = monotonic()
        metrics = select_metrics(self.session.send('Performance.getMetrics'))
        return {'metrics': metrics, 'sample_seconds': round(monotonic() - started, 6)}


    def collect_garbage(self):
        """Experimental GC; never modify DOM, scripts, requests or identities."""
        started = monotonic()
        self.session.send('HeapProfiler.collectGarbage')
        return round(monotonic() - started, 6)


def live_document_counts(page):
    """Count connected main-document elements, iframe elements and frame objects.

    CDP Nodes can include detached or other-document nodes; the main document
    count excludes those and does not traverse shadow roots or child documents.
    No URLs, scripts, text or identifiers are returned.
    """
    started = monotonic()
    counts = page.evaluate('''() => ({
        main_document_elements: document.querySelectorAll('*').length,
        main_document_iframes: document.querySelectorAll('iframe,frame').length
    })''')
    counts['playwright_frames'] = len(page.frames)
    return {'counts': counts, 'sample_seconds': round(monotonic() - started, 6)}


def gc_checkpoint(page_number, interval):
    return interval > 0 and page_number > 0 and page_number % interval == 0
