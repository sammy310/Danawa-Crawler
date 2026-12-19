"""Opt-in, single-interaction browser feasibility probe.

Use only when ordinary browser automation of the public catalog is permitted.
No replay, stealth, custom identity, authentication, bulk crawl, or price writes.
"""
import argparse
import json
import math
import sys
from time import monotonic
from urllib.parse import urlsplit
from collections import Counter

from danawa_catalog_collection import PageKey, PageObservation, category_id, request_key
from danawa_document_audit import inspect_document
from danawa_browser_readiness import CatalogActivity, initial_catalog_ids, wait_initial_ready
from danawa_browser_steps import (apply_action, wait_for_catalog_dom, pagination_snapshot,
                                  catalog_bottom_snapshot, prepare_pagination, SORT_LABELS, SIZE_LABEL)
from danawa_rsc import CatalogSchemaError, parse_catalog, require
from danawa_rsc_csv import preview_rows
from danawa_request_diagnostics import rejection_profile

URL = 'https://prod.danawa.com/list/?cate=112747'
DENIAL = (401, 403, 429, 503)
TIMEOUT = 20000
MAX_BODY = 32 * 1024 * 1024


class ProbeStopped(CatalogSchemaError):
    pass


def guard_status(status):
    if status in DENIAL:
        raise ProbeStopped(f'HTTP {status}: access refused, limited or unavailable; stopping')
    require(status == 200, f'Unexpected HTTP status {status}')


def same_catalog(url, expected_category='112747'):
    try:
        return category_id(url) == expected_category
    except (ValueError, TypeError):
        return False


def is_target_response(response, key):
    if not same_catalog(response.url, key.category_id):
        return False
    # A refusal on the catalog endpoint must not be treated as a timeout
    # just because the refused request does not have a matching body.
    if response.status in DENIAL:
        return True
    req = response.request
    if req.method != 'POST':
        return False
    try:
        actual = request_key({'method': req.method, 'url': req.url,
                              'postData': {'text': req.post_data}})
    except (ValueError, TypeError, AttributeError):
        return False
    return actual == key


class ActionTrace:
    """Bounded, sanitized event counters for one ordinary UI interaction."""

    def __init__(self, key):
        self.key = key
        self.counts = Counter()
        self.statuses = Counter()
        self.rejections = Counter()

    def classify(self, req):
        if not same_catalog(req.url, self.key.category_id) or req.method != 'POST':
            return None
        try:
            actual = request_key({'method': req.method, 'url': req.url,
                                  'postData': {'text': req.post_data}})
        except (ValueError, TypeError, AttributeError):
            return 'unrecognized'
        return 'matched' if actual == self.key else 'other_key'

    def request(self, req):
        kind = self.classify(req)
        if kind:
            self.counts['request_' + kind] += 1
        if kind == 'unrecognized':
            profile = rejection_profile({'method': req.method, 'url': req.url,
                                         'postData': {'text': req.post_data}})
            if profile is not None:
                encoded = json.dumps(profile, sort_keys=True, ensure_ascii=True)
                if encoded in self.rejections or len(self.rejections) < 8:
                    self.rejections[encoded] += 1

    def response(self, response):
        kind = self.classify(response.request)
        if kind:
            self.counts['response_' + kind] += 1
            self.statuses[response.status] += 1

    def failed(self, req):
        kind = self.classify(req)
        if kind:
            self.counts['failed_' + kind] += 1

    def summary(self):
        result = {'counts': dict(sorted(self.counts.items())),
                  'http_statuses': dict(sorted(self.statuses.items()))}
        if self.rejections:
            result['rejected_request_profiles'] = [
                {'count': count, **json.loads(profile)}
                for profile, count in sorted(self.rejections.items())]
        return result


def request_timing_profile(request):
    """Browser-reported relative network intervals, not a second body read."""
    timing = getattr(request, 'timing', None)
    if not isinstance(timing, dict):
        return {}
    result = {}
    for name, first, last in (
            ('request_to_headers_ms', 'requestStart', 'responseStart'),
            ('headers_to_complete_ms', 'responseStart', 'responseEnd')):
        a, b = timing.get(first), timing.get(last)
        if (type(a) in (int, float) and type(b) in (int, float)
                and math.isfinite(a) and math.isfinite(b) and 0 <= a <= b):
            result[name] = round(b - a, 3)
    return result


def decode_observation(response, key, *, profile=None):
    """Decode once; optionally record count-only wall-clock subphase metrics."""
    started = monotonic()
    guard_status(response.status)
    require(is_target_response(response, key), 'Unmatched catalog response')
    mime = response.headers.get('content-type', '').split(';')[0].strip().lower()
    require(mime == 'text/x-component', 'Unexpected catalog response format')
    validated = monotonic()
    body = response.body()
    require(isinstance(body, bytes) and len(body) <= MAX_BODY, 'Invalid catalog response size')
    body_ready = monotonic()
    try:
        decoded = body.decode('utf-8', errors='strict')
    except UnicodeDecodeError as exc:
        raise CatalogSchemaError(
            f'Invalid UTF-8 response bytes at offset {exc.start}') from exc
    text_ready = monotonic()
    # The captured catalog already contained reversibly garbled Korean text
    # inside otherwise valid UTF-8 JSON. Use the same conservative field-level
    # repair as the offline HAR parser; reject any remaining invalid characters.
    page = parse_catalog(decoded, repair_mojibake=True,
                         expected_page=key.page, expected_size=key.size)
    require(page.total_count > 0 and bool(page.products), 'Empty catalog response')
    finished = monotonic()
    if profile is not None:
        profile.update(response_validation=round(validated - started, 6),
                       body_read=round(body_ready - validated, 6),
                       utf8=round(text_ready - body_ready, 6),
                       rsc_parse=round(finished - text_ready, 6),
                       total=round(finished - started, 6),
                       body_bytes=len(body), products=len(page.products),
                       variants=sum(len(p.variants) for p in page.products))
        timing = request_timing_profile(response.request)
        if timing:
            profile['browser_network_timing'] = timing
    return PageObservation(key, page)


def expected_key(action):
    if action == 'new':
        return PageKey('112747', 'NEW', 1, 30)
    if action == 'size90':
        return PageKey('112747', 'BEST', 1, 90)
    if action == 'page2':
        return PageKey('112747', 'BEST', 2, 30)
    raise CatalogSchemaError('Unsupported probe action')


def run_probe(action, *, headless=False, permitted=False, progress=None):
    require(permitted is True, 'Confirm permitted browser automation before running')
    key = expected_key('page2' if action in ('inspect-pagination', 'inspect-bottom') else action)
    started = monotonic()

    def phase(name):
        if progress is not None:
            progress(name, round(monotonic() - started, 3))

    phase('browser_start')
    # Optional dependency, intentionally separate from the production runner.
    from playwright.sync_api import sync_playwright, expect, TimeoutError as PlaywrightTimeout

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        try:
            context = browser.new_context()
            page = context.new_page()
            page.set_default_timeout(TIMEOUT)
            stops = []
            trace = ActionTrace(key)
            tracing = False

            def observe(response):
                # Fail conservatively on explicit denial from the catalog host.
                if urlsplit(response.url).hostname == 'prod.danawa.com' and response.status in DENIAL:
                    stops.append(response.status)
                if tracing:
                    trace.response(response)

            def observe_request(req):
                if tracing:
                    trace.request(req)

            def observe_failed(req):
                if tracing:
                    trace.failed(req)

            def check_stopped():
                if stops:
                    guard_status(stops[0])

            page.on('response', observe)
            if action == 'new':
                activity = CatalogActivity()
                page.on('request', activity.request)
                page.on('requestfinished', activity.finished)
                page.on('requestfailed', activity.finished)
            page.on('request', observe_request)
            page.on('requestfailed', observe_failed)
            phase('initial_navigation')
            initial = page.goto(URL, wait_until='domcontentloaded', timeout=TIMEOUT)
            require(initial is not None, 'Missing initial document response')
            guard_status(initial.status)
            check_stopped()
            require(same_catalog(page.url), 'Unexpected navigation')
            phase('initial_dom')
            page.locator('.dnw-product-list [data-testid="ProductListTitle"] a').first.wait_for(state='visible')
            sort_best = page.get_by_role('tab', name=SORT_LABELS['BEST'], exact=True)
            # Verify the known initial state before triggering one interaction.
            expect(sort_best).to_be_visible(timeout=TIMEOUT)
            expect(sort_best).to_have_attribute('aria-selected', 'true', timeout=TIMEOUT)
            size = page.get_by_label(SIZE_LABEL, exact=True)
            expect(size).to_have_value('30', timeout=TIMEOUT)
            before = inspect_document(page.content(), URL)
            require(before['catalog_product_candidates'] == 30
                    and before['catalog_unique_representative_ids'] == 30,
                    'Initial DOM does not match observed baseline')
            check_stopped()
            if action == 'new':
                # Use the same readiness check as the history preview before clicking NEW.
                phase('initial_settle')
                wait_initial_ready(page, activity, baseline_ids=initial_catalog_ids(initial.text()),
                                   check_stopped=check_stopped, timeout=TIMEOUT)
            if action in ('inspect-pagination', 'inspect-bottom'):
                phase('pagination_inspect')
                snapshot = pagination_snapshot(page)
                check_stopped()
                result = {'category': 'CPU', 'action': action, 'pagination': snapshot,
                          'history_written': False, 'production_ready': False}
                if action == 'inspect-bottom':
                    phase('catalog_bottom')
                    result['before_scroll'] = catalog_bottom_snapshot(page)
                    require(result['before_scroll']['found'], 'Catalog list boundary not found')
                    check_stopped()
                    catalog_bottom_snapshot(page, scroll=True)
                    # Bounded observation of ordinary scroll-triggered rendering;
                    # no page control is clicked, no request is replayed.
                    for delay in (250, 750, 1500):
                        page.wait_for_timeout(delay)
                        check_stopped()
                    result['after_scroll'] = catalog_bottom_snapshot(page)
                    result['pagination_after_scroll'] = pagination_snapshot(page)
                    check_stopped()
                    require(same_catalog(page.url), 'Unexpected navigation after scroll')
                return result
            if action == 'page2':
                phase('pagination_prepare')
                try:
                    prepare_pagination(page, check_stopped=check_stopped, timeout=TIMEOUT)
                except CatalogSchemaError as exc:
                    check_stopped()
                    details = json.dumps(pagination_snapshot(page), ensure_ascii=True)
                    raise CatalogSchemaError(f'{exc}; pagination={details}') from exc
                check_stopped()
            # Register listeners before the single click. A timeout is not
            # permission to retry or relax request validation.
            tracing = True
            action_stage = 'ui_click'
            try:
                phase(action_stage)
                with page.expect_response(lambda response: is_target_response(response, key), timeout=TIMEOUT) as info:
                    apply_action(page, action)
                    action_stage = 'response_wait'
                    phase(action_stage)
                check_stopped()
            except PlaywrightTimeout as exc:
                check_stopped()
                details = json.dumps(trace.summary(), ensure_ascii=True, sort_keys=True)
                extra = ''
                if action == 'page2':
                    try:
                        snapshot = pagination_snapshot(page)
                        check_stopped()
                        extra = '; pagination=' + json.dumps(snapshot, ensure_ascii=True)
                    except ProbeStopped:
                        raise
                    except Exception:
                        extra = '; pagination_snapshot_unavailable'
                raise CatalogSchemaError(
                    f'Timeout at {action_stage}; catalog_events={details}{extra}') from exc
            finally:
                tracing = False
            phase('response_decode')
            observation = decode_observation(info.value, key)
            check_stopped()
            phase('dom_parity')
            wait_for_catalog_dom(page, key.sort, key.size,
                                 [p.code for p in observation.page.products], timeout=TIMEOUT,
                                 page_number=key.page if action == 'page2' else None)
            check_stopped()
            require(same_catalog(page.url), 'Unexpected navigation after interaction')
            phase('csv_preview')
            rows = preview_rows(observation.page)
            # No persistence: report counts only, not raw headers or prices.
            return {'category': 'CPU', 'action': action, 'sort': key.sort,
                    'page': key.page, 'size': key.size, 'products': len(rows),
                    'total_count': observation.page.total_count,
                    'total_pages': observation.page.total_pages,
                    'initial_dom_products': before['catalog_product_candidates'],
                    'dom_order_verified': True, 'page_indicator_verified': action == 'page2',
                    'history_written': False, 'production_ready': False,
                    'elapsed_seconds': round(monotonic() - started, 3),
                    'catalog_events': trace.summary()}
        finally:
            browser.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--action', choices=('new', 'size90', 'page2', 'inspect-pagination', 'inspect-bottom'), default='new')
    cli.add_argument('--headless', action='store_true')
    cli.add_argument('--confirm-permitted', action='store_true',
                     help='Only set after confirming applicable automation/access conditions')
    args = cli.parse_args()
    if not args.confirm_permitted:
        cli.error('This optional probe requires --confirm-permitted; no browser was started')
    print('Chromium mode:', 'headless' if args.headless else 'headed', file=sys.stderr, flush=True)
    def report_phase(name, elapsed):
        print(f'Phase: {name} ({elapsed:.3f}s)', file=sys.stderr, flush=True)

    try:
        result = run_probe(args.action, headless=args.headless, permitted=args.confirm_permitted,
                           progress=report_phase)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:
        # Playwright exceptions can contain URLs or request details.
        print(f'Probe stopped: {str(exc) if isinstance(exc, CatalogSchemaError) else type(exc).__name__}',
              file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
