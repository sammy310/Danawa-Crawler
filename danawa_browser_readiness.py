"""Bounded initial browser readiness observation; no retries or network replay."""
import json
from time import monotonic
from urllib.parse import urlsplit, urljoin, parse_qs
import re
from bs4 import BeautifulSoup

from danawa_rsc import CatalogSchemaError, require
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


def initial_catalog_ids(html):
    """Read exactly the 30 baseline representative IDs from the initial HTML."""
    soup = BeautifulSoup(html, 'html.parser')
    ids = []
    for link in soup.select(PRIMARY_TITLE_SELECTOR):
        url = urlsplit(urljoin('https://prod.danawa.com/', link['href']))
        code = parse_qs(url.query).get('pcode', [])
        require(url.scheme == 'https' and url.netloc == 'prod.danawa.com'
                and url.path == '/info/' and len(code) == 1
                and re.fullmatch('[1-9][0-9]*', code[0]) is not None,
                'Invalid initial catalog product link')
        ids.append(code[0])
    require(len(ids) == 30 and len(set(ids)) == 30,
            f'Initial HTML baseline must contain 30 unique products; found {len(ids)}')
    return tuple(ids)


def ui_snapshot(page, baseline_ids=None):
    """Only known sort/size values and counts, never page text or request bodies."""
    return page.evaluate('''({selector, sorts, sizeLabel, baseline}) => {
        const visible = el => el.getClientRects().length > 0 &&
            getComputedStyle(el).visibility === 'visible';
        const tabs = [...document.querySelectorAll('[role="tab"][aria-selected="true"]')]
            .filter(visible).map(el => el.textContent.trim())
            .filter(label => Object.values(sorts).includes(label));
        const sizes = [...document.querySelectorAll('select[aria-label]')]
            .filter(el => visible(el) && el.getAttribute('aria-label') === sizeLabel)
            .map(el => ['30','60','90'].includes(el.value) ? el.value : 'other');
        const links = [...document.querySelectorAll(selector)].filter(visible);
        const ids = links.map(a => {
            try {
                const url = new URL(a.href);
                return url.origin === 'https://prod.danawa.com' && url.pathname === '/info/'
                    ? url.searchParams.get('pcode') : null;
            } catch (_) { return null; }
        });
        // Extra DOM entries may exist. For readiness only, require every
        // original ID exactly once, in original relative order.
        const expected = baseline === null ? null : new Set(baseline);
        const matching = expected === null ? [] : ids.filter(id => expected.has(id));
        const baselineVerified = baseline === null ? null :
            matching.length === baseline.length && matching.every((id, i) => id === baseline[i]);
        const next = [...document.querySelectorAll('[role="tab"]')]
            .filter(el => visible(el) && el.textContent.trim() === sorts.NEW);
        const targetReady = next.length === 1 &&
            next[0].getAttribute('aria-selected') === 'false' &&
            !next[0].matches(':disabled') &&
            next[0].getAttribute('aria-disabled') !== 'true';
        return {document_ready: document.readyState, selected_sort: tabs,
                page_size: sizes, primary_titles: links.length,
                new_control_ready: targetReady,
                baseline_order_verified: baselineVerified,
                baseline_matches: matching.length,
                extra_titles: baseline === null ? null : links.length - matching.length};
    }''', arg={'selector': PRIMARY_TITLE_SELECTOR,
                'sorts': SORT_LABELS, 'sizeLabel': SIZE_LABEL,
                'baseline': None if baseline_ids is None else list(baseline_ids)})


def initial_ui_ready(snapshot):
    return (snapshot['document_ready'] in ('interactive', 'complete')
            and snapshot['selected_sort'] == [SORT_LABELS['BEST']]
            and snapshot['page_size'] == ['30']
            and snapshot['baseline_order_verified'] is True
            and snapshot['new_control_ready'] is True)


def wait_initial_ready(page, activity, *, baseline_ids, check_stopped, timeout=20000, clock=monotonic):
    """Require a stable catalog UI; prefer quiet but do not require global load.

    Auxiliary POST requests may continue after the catalog is actionable.
    Readiness is a heuristic, not proof of hydration. Access-denial checks
    remain mandatory; no click, reload, or retry occurs here.
    """
    require(len(baseline_ids) == 30 and len(set(baseline_ids)) == 30,
            'Invalid initial baseline IDs')
    start = clock()
    deadline = start + timeout / 1000
    stable_since = None
    while True:
        check_stopped()
        snap = ui_snapshot(page, baseline_ids)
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
