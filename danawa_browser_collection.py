"""Bounded CPU-only browser collection preview, not a production crawler.

One normal browser session, at most four UI actions. No replay, retries,
identity changes, history writes or scheduled execution. Only run where
ordinary browser automation and the proposed collection are permitted.
"""
import argparse
import json
import sys
from time import monotonic
from urllib.parse import urlsplit

from danawa_browser_probe import (URL, TIMEOUT, DENIAL, ActionTrace, guard_status,
                                  same_catalog, is_target_response, decode_observation)
from danawa_browser_steps import (apply_action, prepare_pagination, wait_for_catalog_dom,
                                  SORT_LABELS, SIZE_LABEL, PRIMARY_TITLE_SELECTOR)
from danawa_catalog_collection import (CategorySpec, PageKey, checked_page,
                                       collect_category)
from danawa_rsc import CatalogSchemaError, require
from danawa_browser_readiness import (CatalogActivity, initial_catalog_ids, ui_snapshot,
                                      wait_initial_ready)

SPEC = CategorySpec('CPU', '112747', 2)
WARMUP = PageKey('112747', 'NEW', 1, 30)
PLAN = (PageKey('112747', 'NEW', 1, 90),
        PageKey('112747', 'BEST', 1, 90),
        PageKey('112747', 'BEST', 2, 90))


class BrowserPageProvider:
    """Restricted state machine implementing the existing PageProvider protocol.

    A failed action permanently invalidates this instance. No cached warmup
    data is substituted for a later BEST observation.
    """
    def __init__(self, transition):
        self.transition = transition
        self.index = 0
        self.failed = False

    def fetch(self, key):
        require(not self.failed, 'Browser provider already failed')
        try:
            require(self.index < len(PLAN) and key == PLAN[self.index],
                    'Unsupported or out-of-order browser collection key')
            if self.index == 0:
                warmup = self.transition('new', WARMUP)
                require(warmup.key == WARMUP and warmup.page.page == WARMUP.page
                        and warmup.page.page_size == WARMUP.size, 'Invalid warmup observation')
            action = ('size90', 'best', 'page2')[self.index]
            result = self.transition(action, key)
            require(result.key == key and result.page.page == key.page
                    and result.page.page_size == key.size, 'Wrong browser observation')
            self.index += 1
            return result
        except Exception:
            self.failed = True
            raise


def run_collection(*, permitted=False, headless=False, progress=None):
    require(permitted is True, 'Confirm permitted browser collection before running')
    from playwright.sync_api import sync_playwright, expect, TimeoutError as PlaywrightTimeout

    started = monotonic()
    actions = []

    def phase(name):
        if progress is not None:
            progress(name, round(monotonic() - started, 3))

    phase('browser_start')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        try:
            page = browser.new_context().new_page()
            page.set_default_timeout(TIMEOUT)
            stops = []
            activity = CatalogActivity()

            def observe(response):
                if urlsplit(response.url).hostname == 'prod.danawa.com' and response.status in DENIAL:
                    stops.append(response.status)

            def check_stopped():
                if stops:
                    guard_status(stops[0])

            page.on('response', observe)
            page.on('request', activity.request)
            page.on('requestfinished', activity.finished)
            page.on('requestfailed', activity.finished)
            phase('initial_navigation')
            initial = page.goto(URL, wait_until='domcontentloaded', timeout=TIMEOUT)
            require(initial is not None, 'Missing initial response')
            guard_status(initial.status)
            check_stopped()
            require(same_catalog(page.url), 'Unexpected navigation')
            phase('initial_dom')
            expect(page.get_by_role('tab', name=SORT_LABELS['BEST'], exact=True)).to_have_attribute(
                'aria-selected', 'true', timeout=TIMEOUT)
            expect(page.get_by_label(SIZE_LABEL, exact=True)).to_have_value('30', timeout=TIMEOUT)
            baseline_ids = initial_catalog_ids(initial.text())
            check_stopped()
            phase('initial_settle')
            readiness = wait_initial_ready(page, activity, baseline_ids=baseline_ids,
                                           check_stopped=check_stopped,
                                           timeout=TIMEOUT)
            phase('initial_ready')

            def transition(action, key):
                check_stopped()
                label = f'{action}:{key.sort}:{key.page}:{key.size}'
                require(len(actions) < 4, 'Browser action budget exhausted')
                phase(f'{label}:prepare')
                if action == 'page2':
                    prepare_pagination(page, check_stopped=check_stopped, timeout=TIMEOUT)
                check_stopped()
                trace = ActionTrace(key)
                page.on('request', trace.request)
                page.on('response', trace.response)
                page.on('requestfailed', trace.failed)
                stage = 'ui_click'
                try:
                    phase(f'{label}:{stage}')
                    with page.expect_response(lambda r: is_target_response(r, key),
                                              timeout=TIMEOUT) as info:
                        if action == 'best':
                            page.get_by_role('tab', name=SORT_LABELS['BEST'], exact=True).click()
                        else:
                            apply_action(page, action)
                        stage = 'response_wait'
                        phase(f'{label}:{stage}')
                    check_stopped()
                    phase(f'{label}:decode')
                    obs = decode_observation(info.value, key)
                    check_stopped()
                    stage = 'dom_parity'
                    phase(f'{label}:{stage}')
                    wait_for_catalog_dom(page, key.sort, key.size,
                                         [p.code for p in obs.page.products],
                                         timeout=TIMEOUT,
                                         page_number=key.page if action == 'page2' else None)
                    check_stopped()
                    require(same_catalog(page.url), 'Unexpected navigation after interaction')
                    actions.append({'action': action, 'sort': key.sort, 'page': key.page,
                                    'size': key.size, 'products': len(obs.page.products),
                                    'total_count': obs.page.total_count,
                                    'total_pages': obs.page.total_pages,
                                    'included_in_preview': key in PLAN,
                                    'elapsed_seconds': round(monotonic() - started, 3),
                                    'events': trace.summary()})
                    return obs
                except PlaywrightTimeout as exc:
                    check_stopped()
                    details = json.dumps(trace.summary(), ensure_ascii=True, sort_keys=True)
                    try:
                        snapshot = ui_snapshot(page)
                    except Exception:
                        snapshot = {'unavailable': True}
                    check_stopped()
                    state = json.dumps({**snapshot, **activity.summary()},
                                       ensure_ascii=True, sort_keys=True)
                    raise CatalogSchemaError(
                        f'{label}: timeout at {stage}; catalog_events={details}; ui_state={state}') from exc
                finally:
                    page.remove_listener('request', trace.request)
                    page.remove_listener('response', trace.response)
                    page.remove_listener('requestfailed', trace.failed)

            preview = collect_category(SPEC, BrowserPageProvider(transition))
            check_stopped()
            phase('collection_complete')
            return {'category': SPEC.name, 'best_page_cap': SPEC.best_page_cap,
                    'initial_readiness': readiness,
                    'actions': actions, 'raw_rows': preview.raw_rows,
                    'unique_rows': len(preview.rows),
                    'new_best_overlap': preview.new_best_overlap,
                    'requested_pages': [{'sort': k.sort, 'page': k.page, 'size': k.size}
                                        for k in preview.requested_pages],
                    'elapsed_seconds': round(monotonic() - started, 3),
                    'history_written': False, 'production_ready': False}
        finally:
            browser.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--confirm-permitted', action='store_true')
    cli.add_argument('--headless', action='store_true')
    args = cli.parse_args()
    if not args.confirm_permitted:
        cli.error('Confirm permitted browser collection; no browser was started')
    try:
        result = run_collection(permitted=True, headless=args.headless,
                                progress=lambda name, seconds: print(
                                    f'Phase: {name} ({seconds:.3f}s)', file=sys.stderr, flush=True))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(f'Collection stopped: {str(exc) if isinstance(exc, CatalogSchemaError) else type(exc).__name__}',
              file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
