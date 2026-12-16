"""Bounded configured-category browser collection preview, not a production crawler.

One normal browser session, at most thirty-two UI actions. No replay, retries,
identity changes, history writes or scheduled execution. Only run where
ordinary browser automation and the proposed collection are permitted.
"""
import argparse
import json
import sys
from time import monotonic
from pathlib import Path
from urllib.parse import urlsplit

from danawa_browser_probe import (TIMEOUT, DENIAL, ActionTrace, guard_status,
                                  same_catalog, is_target_response, decode_observation)
from danawa_browser_steps import (apply_action, prepare_pagination, wait_for_catalog_dom,
                                  catalog_dom_report, inspect_pagination_end, prepare_next_group,
                                  pagination_snapshot, pagination_neighborhood,
                                  SORT_LABELS, SIZE_LABEL, MAX_PREVIEW_PAGE, GROUP_BOUNDARIES)
from danawa_catalog_collection import (CategorySpec, PageKey, collect_category,
                                       read_categories, OBSERVED_CODES)
from danawa_rsc import CatalogSchemaError, require
from danawa_history_audit import read_history, compare_collection_history
from danawa_browser_readiness import (CatalogActivity, initial_catalog_ids, ui_snapshot,
                                      wait_initial_ready)

SPEC = CategorySpec('CPU', '112747', 2)
WARMUP = PageKey('112747', 'NEW', 1, 30)
MAX_BEST_PAGES = MAX_PREVIEW_PAGE
# Both group boundaries have passed real-browser verification.
# Allow the original configured caps only, at most 30 BEST pages.
PREVIEW_SCOPES = {
    'CPU': ('112747', 4), 'RAM': ('112752', 10),
    'SSD': ('112760', 5), 'VGA': ('112753', 10),
    'MBoard': ('112751', 10), 'HDD': ('112763', 3),
    'Power': ('112777', 10), 'Cooler': ('11236855', 20),
    'Case': ('112775', 10), 'Monitor': ('112757', 25),
    'Speaker': ('11252452', 20), 'Headphone': ('11252453', 10),
    'Earphone': ('11252571', 30), 'Headset': ('11252451', 5),
    'Keyboard': ('112782', 10), 'Mouse': ('112787', 20),
    'Laptop': ('112758', 30),
}


def plan_for(best_pages, *, category='CPU'):
    require(category in PREVIEW_SCOPES, 'Unverified preview category')
    code, cap = PREVIEW_SCOPES[category]
    require(code in OBSERVED_CODES and type(best_pages) is int and 1 <= best_pages <= cap,
            'Preview exceeds category validation scope')
    return (PageKey(code, 'NEW', 1, 90),
            *(PageKey(code, 'BEST', n, 90) for n in range(1, best_pages + 1)))


PLAN = plan_for(SPEC.best_page_cap)


class BrowserPageProvider:
    """Restricted state machine implementing the existing PageProvider protocol.

    A failed action permanently invalidates this instance. No cached warmup
    data is substituted for a later BEST observation.
    """
    def __init__(self, transition, *, best_pages=SPEC.best_page_cap, category='CPU'):
        self.transition = transition
        self.plan = plan_for(best_pages, category=category)
        self.warmup = PageKey(self.plan[0].category_id, 'NEW', 1, 30)
        self.index = 0
        self.failed = False
        self.observations = []

    def fetch(self, key):
        require(not self.failed, 'Browser provider already failed')
        try:
            require(self.index < len(self.plan) and key == self.plan[self.index],
                    'Unsupported or out-of-order browser collection key')
            if self.index == 0:
                warmup = self.transition('new', self.warmup)
                require(warmup.key == self.warmup and warmup.page.page == self.warmup.page
                        and warmup.page.page_size == self.warmup.size, 'Invalid warmup observation')
            action = ('size90' if self.index == 0 else 'best' if self.index == 1
                      else 'next_group' if key.page in GROUP_BOUNDARIES
                      else f'page{key.page}')
            result = self.transition(action, key)
            require(result.key == key and result.page.page == key.page
                    and result.page.page_size == key.size, 'Wrong browser observation')
            self.observations.append(result)
            self.index += 1
            return result
        except Exception:
            self.failed = True
            raise


def action_timings(phases, label, finished):
    """Wall-clock intervals; decode includes response body retrieval.

    DOM parity includes waiting for rendering and browser scheduling, not
    just the predicate's CPU time. These measurements add no browser calls.
    """
    names = ('prepare', 'ui_click', 'response_wait', 'decode', 'dom_parity')
    stamps = dict(phases)
    times = [stamps[f'{label}:{stage}'] for stage in names] + [finished]
    require(all(a <= b for a, b in zip(times, times[1:])),
            'Invalid phase timestamps')
    return {**{stage: round(b - a, 3) for stage, a, b in
               zip(names, times, times[1:])},
            'total': round(times[-1] - times[0], 3)}


def run_collection(*, permitted=False, headless=False, progress=None,
                   best_pages=SPEC.best_page_cap, audit_history=False, category='CPU',
                   inspect_end=False, profile_browser=False, gc_interval=0, return_preview=False):
    require(permitted is True, 'Confirm permitted browser collection before running')
    require(type(gc_interval) is int and 0 <= gc_interval <= MAX_BEST_PAGES
            and (gc_interval == 0 or profile_browser is True),
            'GC interval requires browser profiling and a value from 0 to 30')
    plan = plan_for(best_pages, category=category)
    configured = read_categories('CrawlingCategory.csv')[category]
    require(configured.category_id == plan[0].category_id and best_pages <= configured.best_page_cap,
            'Preview exceeds configured category collection scope')
    spec = CategorySpec(configured.name, configured.category_id, best_pages)
    url = f'https://prod.danawa.com/list/?cate={spec.category_id}'
    history_path = Path('crawl_data') / f'{spec.name}.csv'
    history = None
    if audit_history:
        with history_path.open(encoding='utf-8-sig', newline='') as handle:
            history_date, history = read_history(handle)
    from playwright.sync_api import sync_playwright, expect, TimeoutError as PlaywrightTimeout

    started = monotonic()
    actions = []
    phase_times = []

    def phase(name):
        seconds = monotonic() - started
        phase_times.append((name, seconds))
        if progress is not None:
            progress(name, round(seconds, 3))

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
            initial = page.goto(url, wait_until='domcontentloaded', timeout=TIMEOUT)
            require(initial is not None, 'Missing initial response')
            guard_status(initial.status)
            check_stopped()
            require(same_catalog(page.url, spec.category_id), 'Unexpected navigation')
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
            profiler = None
            initial_profile = None
            if profile_browser:
                from danawa_browser_profile import BrowserProfile, live_document_counts, gc_checkpoint
                profiler = BrowserProfile(page)
                initial_profile = profiler.sample()
                initial_profile['live_document'] = live_document_counts(page)
                check_stopped()

            def transition(action, key):
                check_stopped()
                label = f'{action}:{key.sort}:{key.page}:{key.size}'
                require(len(actions) < len(plan) + 1, 'Browser action budget exhausted')
                phase(f'{label}:prepare')
                group_control = None
                if action == 'next_group':
                    require(key.page in GROUP_BOUNDARIES and key in plan,
                            'Unverified page group transition')
                    group_control = prepare_next_group(
                        page, check_stopped=check_stopped, timeout=TIMEOUT,
                        current_page=key.page - 1, target_page=key.page)
                elif key.page > 1:
                    prepare_pagination(page, check_stopped=check_stopped, timeout=TIMEOUT,
                                       current_page=key.page - 1, target_page=key.page)
                check_stopped()
                trace = ActionTrace(key)
                page.on('request', trace.request)
                page.on('response', trace.response)
                page.on('requestfailed', trace.failed)
                stage = 'ui_click'
                expected_ids = None
                try:
                    phase(f'{label}:{stage}')
                    with page.expect_response(lambda r: is_target_response(r, key),
                                              timeout=TIMEOUT) as info:
                        if action == 'best':
                            page.get_by_role('tab', name=SORT_LABELS['BEST'], exact=True).click()
                        elif action == 'next_group':
                            group_control.click()
                        else:
                            apply_action(page, action)
                        stage = 'response_wait'
                        phase(f'{label}:{stage}')
                    check_stopped()
                    stage = 'decode'
                    phase(f'{label}:{stage}')
                    decode_profile = {}
                    obs = decode_observation(info.value, key, profile=decode_profile)
                    check_stopped()
                    stage = 'dom_parity'
                    phase(f'{label}:{stage}')
                    expected_ids = [p.code for p in obs.page.products]
                    parity = wait_for_catalog_dom(page, key.sort, key.size, expected_ids,
                                                  timeout=TIMEOUT,
                                                  page_number=key.page if key.page > 1 else None,
                                                  allow_extra_titles=True)
                    check_stopped()
                    require(same_catalog(page.url, spec.category_id), 'Unexpected navigation after interaction')
                    timings = action_timings(phase_times, label, monotonic() - started)
                    actions.append({'action': action, 'sort': key.sort, 'page': key.page,
                                    'size': key.size, 'products': len(obs.page.products),
                                    'total_count': obs.page.total_count,
                                    'total_pages': obs.page.total_pages,
                                    'included_in_preview': key in plan,
                                    'dom_verification': parity,
                                    'phase_seconds': timings,
                                    'decode_profile': decode_profile,
                                    'elapsed_seconds': round(monotonic() - started, 3),
                                    'events': trace.summary()})
                    if profiler is not None:
                        profile = profiler.sample()
                        profile['live_document'] = live_document_counts(page)
                        actions[-1]['browser_profile'] = profile
                        check_stopped()
                        if key.sort == 'BEST' and gc_checkpoint(key.page, gc_interval):
                            phase(f'{label}:gc_checkpoint')
                            gc_started = monotonic()
                            gc_seconds = profiler.collect_garbage()
                            check_stopped()
                            after = profiler.sample()
                            after['live_document'] = live_document_counts(page)
                            check_stopped()
                            # Keep the same full response/DOM contract after GC.
                            post_gc_parity = wait_for_catalog_dom(
                                page, key.sort, key.size, expected_ids, timeout=TIMEOUT,
                                page_number=key.page if key.page > 1 else None,
                                allow_extra_titles=True)
                            check_stopped()
                            require(same_catalog(page.url, spec.category_id),
                                    'Unexpected navigation after GC checkpoint')
                            actions[-1]['gc_checkpoint'] = {
                                'gc_seconds': gc_seconds,
                                'after': after,
                                'dom_verification': post_gc_parity,
                                'total_seconds': round(monotonic() - gc_started, 6),
                            }
                    return obs
                except PlaywrightTimeout as exc:
                    check_stopped()
                    details = json.dumps(trace.summary(), ensure_ascii=True, sort_keys=True)
                    try:
                        snapshot = ui_snapshot(page)
                        if action == 'next_group':
                            snapshot['pagination'] = pagination_snapshot(page)
                            snapshot['pagination_neighborhood'] = pagination_neighborhood(page)
                        if expected_ids is not None:
                            snapshot['dom_comparison'] = catalog_dom_report(
                                page, key.sort, key.size, expected_ids,
                                page_number=key.page if key.page > 1 else None)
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

            provider = BrowserPageProvider(transition, best_pages=best_pages, category=category)
            preview = collect_category(spec, provider)
            check_stopped()
            audit = None
            if history is not None:
                phase('history_audit')
                audit = compare_collection_history(preview, provider.observations, history)
                audit['history_latest_date'] = history_date
                audit['history_path'] = history_path.as_posix()
            check_stopped()
            end_controls = None
            if inspect_end:
                phase('inspect_end_pagination')
                end_controls = inspect_pagination_end(page, check_stopped=check_stopped)
                end_controls['last_collected_page'] = preview.requested_pages[-1].page
                end_controls['reported_total_pages'] = provider.observations[-1].page.total_pages
            check_stopped()
            phase('collection_complete')
            report = {'category': spec.name, 'best_page_cap': spec.best_page_cap,
                    'configured_best_page_cap': configured.best_page_cap,
                    'initial_readiness': readiness,
                    'browser_mode': 'headless' if headless else 'headed',
                    'initial_browser_profile': initial_profile,
                    'gc_interval': gc_interval,
                    'pagination_end': end_controls,
                    'actions': actions, 'raw_rows': preview.raw_rows,
                    'unique_rows': len(preview.rows),
                    'new_best_overlap': preview.new_best_overlap,
                    'requested_pages': [{'sort': k.sort, 'page': k.page, 'size': k.size}
                                        for k in preview.requested_pages],
                    'elapsed_seconds': round(monotonic() - started, 3),
                    'history_audit': audit,
                    'history_written': False, 'production_ready': False}
            # Internal callers can consume verified rows without logging them.
            return (report, preview) if return_preview else report
        finally:
            browser.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--confirm-permitted', action='store_true')
    cli.add_argument('--headless', action='store_true')
    cli.add_argument('--category', choices=tuple(PREVIEW_SCOPES), default='CPU')
    cli.add_argument('--best-pages', type=int, choices=range(1, MAX_BEST_PAGES + 1),
                     default=SPEC.best_page_cap,
                     help='BEST page cap (default: 2; configured category cap, max 30)')
    cli.add_argument('--audit-history', action='store_true',
                     help='Read-only comparison against the selected category history CSV')
    cli.add_argument('--inspect-pagination-end', action='store_true',
                     help='After successful collection, inspect pagination controls with one scroll; no click')
    cli.add_argument('--profile-browser', action='store_true',
                     help='Sample count-only Chromium performance metrics after verified actions')
    cli.add_argument('--gc-interval', type=int, choices=range(0, MAX_BEST_PAGES + 1),
                     default=0, metavar='N',
                     help='Experimental GC every N verified BEST pages (requires --profile-browser; 0 disables)')
    args = cli.parse_args()
    if args.gc_interval and not args.profile_browser:
        cli.error('--gc-interval requires --profile-browser')
    if not args.confirm_permitted:
        cli.error('Confirm permitted browser collection; no browser was started')
    try:
        result = run_collection(permitted=True, headless=args.headless,
                                best_pages=args.best_pages, audit_history=args.audit_history,
                                category=args.category, inspect_end=args.inspect_pagination_end,
                                profile_browser=args.profile_browser, gc_interval=args.gc_interval,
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
