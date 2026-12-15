"""Bounded initial browser readiness observation; no retries or network replay."""
from time import monotonic
from urllib.parse import urlsplit

from danawa_rsc import require
from danawa_browser_steps import PRIMARY_TITLE_SELECTOR, SORT_LABELS, SIZE_LABEL

MIN_SETTLE = 1.5
QUIET_SECONDS = 0.75


class CatalogActivity:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.pending = set()
        self.last_event = clock()
        self.started = 0
        self.completed = 0

    @staticmethod
    def relevant(req):
        return (req.method == 'POST'
                and urlsplit(req.url).hostname == 'prod.danawa.com'
                and urlsplit(req.url).path == '/list/')

    def request(self, req):
        if self.relevant(req):
            self.pending.add(req)
            self.started += 1
            self.last_event = self.clock()

    def finished(self, req):
        if req in self.pending:
            self.pending.remove(req)
            self.completed += 1
            self.last_event = self.clock()

    def quiet(self):
        return not self.pending and self.clock() - self.last_event >= QUIET_SECONDS

    def summary(self):
        return {'catalog_requests_started': self.started,
                'catalog_requests_completed': self.completed,
                'catalog_requests_pending': len(self.pending)}


def ui_snapshot(page):
    """Only known sort/size values and counts, never page text or request bodies."""
    return page.evaluate('''({selector, sorts, sizeLabel}) => {
        const visible = el => el.getClientRects().length > 0 &&
            getComputedStyle(el).visibility === 'visible';
        const tabs = [...document.querySelectorAll('[role="tab"][aria-selected="true"]')]
            .filter(visible).map(el => el.textContent.trim())
            .filter(label => Object.values(sorts).includes(label));
        const sizes = [...document.querySelectorAll('select[aria-label]')]
            .filter(el => visible(el) && el.getAttribute('aria-label') === sizeLabel)
            .map(el => ['30','60','90'].includes(el.value) ? el.value : 'other');
        const links = [...document.querySelectorAll(selector)].filter(visible);
        return {document_ready: document.readyState, selected_sort: tabs,
                page_size: sizes, primary_titles: links.length};
    }''', arg={'selector': PRIMARY_TITLE_SELECTOR,
                'sorts': SORT_LABELS, 'sizeLabel': SIZE_LABEL})


def wait_initial_ready(page, activity, *, check_stopped, timeout=20000):
    """Wait for initial DOM and relevant request activity to settle.

    This is a conservative heuristic, not proof of React hydration.
    It performs no click, reload, or automatic retry.
    """
    start = monotonic()
    deadline = start + timeout / 1000
    while True:
        check_stopped()
        snap = ui_snapshot(page)
        if (snap['document_ready'] == 'complete'
                and snap['selected_sort'] == [SORT_LABELS['BEST']]
                and snap['page_size'] == ['30']
                and snap['primary_titles'] == 30
                and monotonic() - start >= MIN_SETTLE
                and activity.quiet()):
            check_stopped()
            return {**snap, **activity.summary(),
                    'settle_seconds': round(monotonic() - start, 3)}
        require(monotonic() < deadline,
                'Initial catalog readiness timed out; no UI action attempted')
        page.wait_for_timeout(250)
