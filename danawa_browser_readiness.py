"""Bounded initial browser readiness observation; no retries or network replay."""
import json
from time import monotonic
from urllib.parse import urlsplit

from danawa_rsc import CatalogSchemaError
from danawa_browser_steps import PRIMARY_TITLE_SELECTOR, SORT_LABELS, SIZE_LABEL

MIN_SETTLE = 2.0
QUIET_SECONDS = 0.75
MAX_QUIET_GRACE = 4.0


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
        const next = [...document.querySelectorAll('[role="tab"]')]
            .filter(el => visible(el) && el.textContent.trim() === sorts.NEW);
        const targetReady = next.length === 1 &&
            next[0].getAttribute('aria-selected') === 'false' &&
            !next[0].matches(':disabled') &&
            next[0].getAttribute('aria-disabled') !== 'true';
        return {document_ready: document.readyState, selected_sort: tabs,
                page_size: sizes, primary_titles: links.length,
                new_control_ready: targetReady};
    }''', arg={'selector': PRIMARY_TITLE_SELECTOR,
                'sorts': SORT_LABELS, 'sizeLabel': SIZE_LABEL})


def initial_ui_ready(snapshot):
    return (snapshot['document_ready'] in ('interactive', 'complete')
            and snapshot['selected_sort'] == [SORT_LABELS['BEST']]
            and snapshot['page_size'] == ['30']
            and snapshot['primary_titles'] == 30
            and snapshot['new_control_ready'] is True)


def wait_initial_ready(page, activity, *, check_stopped, timeout=20000, clock=monotonic):
    """Require a stable catalog UI; prefer quiet but do not require global load.

    Auxiliary POST requests may continue after the catalog is actionable.
    Readiness is a heuristic, not proof of hydration. Access-denial checks
    remain mandatory; no click, reload, or retry occurs here.
    """
    start = clock()
    deadline = start + timeout / 1000
    stable_since = None
    while True:
        check_stopped()
        snap = ui_snapshot(page)
        now = clock()
        if initial_ui_ready(snap):
            if stable_since is None:
                stable_since = now
        else:
            stable_since = None
        stable = 0.0 if stable_since is None else now - stable_since
        quiet = activity.quiet()
        details = {**snap, **activity.summary(), 'catalog_quiet': quiet,
                   'settle_seconds': round(now - start, 3),
                   'stable_ui_seconds': round(stable, 3)}
        if now >= deadline:
            raise CatalogSchemaError(
                'Initial catalog readiness timed out; no UI action attempted; '
                + 'ui_state=' + json.dumps(details, ensure_ascii=True, sort_keys=True))
        if stable_since is not None and stable >= MIN_SETTLE and (
                quiet or stable >= MAX_QUIET_GRACE):
            check_stopped()
            return {**details, 'readiness_basis': 'stable_ui_and_quiet' if quiet
                    else 'stable_ui_after_auxiliary_grace'}
        page.wait_for_timeout(250)
