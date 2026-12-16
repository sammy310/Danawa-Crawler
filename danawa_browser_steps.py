"""Ordinary catalog UI actions and post-action DOM parity checks."""

SORT_LABELS = {'BEST': '인기상품순', 'NEW': '신상품순'}
SIZE_LABEL = '페이지당 아이템 개수'
MAX_PREVIEW_PAGE = 30
NEXT_GROUP_PAGE = 11
GROUP_BOUNDARIES = (11, 21)
NEXT_GROUP_LABEL = '다음 페이지 그룹'
PRIMARY_TITLE_SELECTOR = ('#productListArea .dnw-product-list > .dnw-catalog-item > '
                          '.dnw-product-list-item > .dnw-product-info '
                          '[data-testid="ProductListTitle"] a[href]')


def apply_action(page, action):
    if action == 'new':
        page.get_by_role('tab', name=SORT_LABELS['NEW'], exact=True).click()
    elif action == 'size90':
        page.get_by_label(SIZE_LABEL, exact=True).select_option('90')
    elif action in tuple(f'page{n}' for n in range(2, MAX_PREVIEW_PAGE + 1)
                         if n not in GROUP_BOUNDARIES):
        page.get_by_role('button', name=f'페이지 {action[4:]}', exact=True).click()
    else:
        raise ValueError('Unsupported browser action')


# Both the success predicate and the failure diagnostic use the same DOM
# comparison. No DOM-only product is returned to the collection provider.
DOM_COMPARISON = '''({sortLabel, sizeLabel, size, ids, selector, pageNumber}) => {
    const visible = el => el.getClientRects().length > 0 &&
        getComputedStyle(el).visibility === 'visible';
    const tabs = [...document.querySelectorAll('[role="tab"][aria-selected="true"]')]
        .filter(el => visible(el) && el.textContent.trim() === sortLabel);
    const sizes = [...document.querySelectorAll('select[aria-label]')]
        .filter(el => visible(el) && el.getAttribute('aria-label') === sizeLabel);
    const active = [...document.querySelectorAll('button[aria-current="page"]')]
        .filter(el => visible(el) && /^페이지 [0-9]+$/.test(el.getAttribute('aria-label') || ''));
    const pageMatches = pageNumber === null ||
        (active.length === 1 && active[0].getAttribute('aria-label') === '페이지 ' + pageNumber);
    const links = [...document.querySelectorAll(selector)].filter(visible);
    const expected = new Set(ids);
    const invalidReasons = {};
    let ambiguousExpectedLinks = 0;
    const actual = links.map(a => {
        let reason;
        try {
            const url = new URL(a.href);
            const codes = url.searchParams.getAll('pcode');
            if (url.origin !== 'https://prod.danawa.com') reason = 'other_origin';
            else if (url.pathname !== '/info/') reason = 'other_path';
            else if (codes.length !== 1) reason = 'pcode_count';
            else if (!/^[1-9][0-9]*$/.test(codes[0])) reason = 'pcode_format';
            else return codes[0];
            // A malformed link claiming a response ID is ambiguous, not
            // an unrelated extra. Do not follow or resolve such links.
            if (codes.some(code => expected.has(code))) ambiguousExpectedLinks++;
        } catch (_) { reason = 'unparseable'; }
        invalidReasons[reason] = (invalidReasons[reason] || 0) + 1;
        return null;
    });
    const matched = actual.filter(id => expected.has(id));
    const uniqueMatches = new Set(matched);
    const validExpected = expected.size === ids.length && ids.length > 0;
    const orderMatches = validExpected && matched.length === ids.length &&
        matched.every((id, i) => id === ids[i]);
    return {expected_titles: ids.length, actual_titles: actual.length,
            matched_titles: matched.length, missing_titles: ids.length - uniqueMatches.size,
            duplicate_expected_titles: matched.length - uniqueMatches.size,
            extra_titles: actual.length - matched.length,
            invalid_links: actual.filter(id => id === null).length,
            invalid_link_reasons: invalidReasons,
            ambiguous_expected_links: ambiguousExpectedLinks,
            response_order_verified: orderMatches,
            sort_verified: tabs.length === 1,
            size_verified: sizes.length === 1 && sizes[0].value === String(size),
            page_indicator_verified: pageNumber === null ? null : pageMatches,
            page_matches: pageMatches};
}'''


def dom_comparison_args(sort, size, product_ids, page_number):
    return {'sortLabel': SORT_LABELS[sort], 'sizeLabel': SIZE_LABEL, 'size': size,
            'ids': [str(code) for code in product_ids],
            'selector': PRIMARY_TITLE_SELECTOR, 'pageNumber': page_number}


def catalog_dom_report(page, sort, size, product_ids, *, page_number=None):
    """Return only counts and verification flags, without raw links or IDs."""
    return page.evaluate(DOM_COMPARISON,
                         arg=dom_comparison_args(sort, size, product_ids, page_number))


def wait_for_catalog_dom(page, sort, size, product_ids, timeout=20000, *,
                         page_number=None, allow_extra_titles=False):
    """Validate all response IDs exactly once in order, plus sort/size/page.

    Strict full equality is the default. The bounded collection preview can
    explicitly allow unrelated title links, even if they do not use the
    canonical product URL format. They are counted but never followed or
    used as price observations. Malformed links claiming expected IDs fail.
    """
    args = dom_comparison_args(sort, size, product_ids, page_number)
    args['allowExtraTitles'] = allow_extra_titles is True
    predicate = '''arg => {
        const report = (''' + DOM_COMPARISON + ''')(arg);
        if (!report.sort_verified || !report.size_verified || !report.page_matches ||
            !report.response_order_verified || report.ambiguous_expected_links !== 0 ||
            (!arg.allowExtraTitles && (report.extra_titles !== 0 ||
                                      report.invalid_links !== 0))) return false;
        return {...report, match_mode: report.extra_titles === 0
            ? 'exact' : 'ordered_response_with_extra_titles'};
    }'''
    handle = page.wait_for_function(predicate, arg=args, timeout=timeout)
    try:
        return handle.json_value()
    finally:
        handle.dispose()


def pagination_snapshot(page):
    """Inspect current rendered controls, without clicks or page navigation.

    Return only bounded, known pagination-shaped text and attribute values.
    Do not output links, full DOM, raw arbitrary text or request data.
    """
    return page.evaluate('''selector => {
        const visible = el => el.getClientRects().length > 0 &&
            getComputedStyle(el).visibility === 'visible';
        const knownLabel = s => {
            s = (s || '').trim().replace(/\\s+/g, ' ');
            return /^(?:[0-9]{1,4}|[0-9]{1,4}\\s*페이지|페이지\\s*[0-9]{1,4}|(?:다음|이전|첫|마지막|현재)\\s*(?:페이지(?:\\s*그룹)?)?|더\\s*보기|상품\\s*더\\s*보기|next(?: page)?|previous(?: page)?|page\\s*[0-9]{1,4})$/i.test(s)
                ? s : null;
        };
        const candidates = [];
        const controls = document.querySelectorAll(
            'button,a,[role="button"],[role="link"],[aria-current],[tabindex]');
        for (const el of controls) {
            if (!visible(el) || el.closest('.dnw-catalog-item')) continue;
            const text = knownLabel(el.textContent);
            const label = knownLabel(el.getAttribute('aria-label'));
            const current = el.getAttribute('aria-current');
            const testId = el.getAttribute('data-testid') || '';
            const paginationMarker = /paginat|paging|page[-_]?number|page[-_]?button/i.test(
                testId + ' ' + String(el.className || ''));
            if (!text && !label && current !== 'page' && !paginationMarker) continue;
            if (text && /^[0-9]+$/.test(text) && Number(text) > 100 &&
                !label && !paginationMarker && current !== 'page') continue;
            const role = el.getAttribute('role');
            candidates.push({
                tag: el.tagName.toLowerCase(),
                role: ['button','link','tab','navigation'].includes(role) ? role : null,
                text, label, current: ['page','true','false'].includes(current) ? current : null,
                disabled: el.hasAttribute('disabled') || el.getAttribute('aria-disabled') === 'true',
                pagination_marker: paginationMarker
            });
            if (candidates.length >= 60) break;
        }
        return {controls: candidates, capped: candidates.length === 60,
                catalog_titles: [...document.querySelectorAll(
                    '.dnw-product-list .dnw-product-info [data-testid="ProductListTitle"] a[href]')]
                    .filter(visible).length,
                primary_catalog_titles: [...document.querySelectorAll(selector)].filter(visible).length};
    }''', arg=PRIMARY_TITLE_SELECTOR)


def catalog_bottom_snapshot(page, *, scroll=False):
    """Read catalog geometry; optionally scroll once to its lower boundary."""
    return page.evaluate('''scroll => {
        const list = document.querySelector('#productListArea .dnw-product-list');
        if (!list) return {found: false};
        const rect = list.getBoundingClientRect();
        const bottom = window.scrollY + rect.bottom;
        if (scroll) window.scrollTo({top: Math.max(0, bottom - innerHeight + 160),
                                     behavior: 'instant'});
        return {found: true, list_bottom: Math.round(bottom),
                scroll_y: Math.round(window.scrollY),
                viewport_height: Math.round(innerHeight),
                document_height: document.documentElement.scrollHeight};
    }''', arg=scroll)


def numbered_pagination_state(page, current_page, target_page):
    """Read numbered controls in one browser call, without clicking."""
    return page.evaluate('''({current, target}) => {
        const visible = el => el.getClientRects().length > 0 &&
            getComputedStyle(el).visibility === 'visible' &&
            !el.closest('[aria-hidden="true"],[inert]');
        const buttons = [...document.querySelectorAll('button[aria-label]')]
            .filter(el => !el.closest('.dnw-catalog-item') && visible(el));
        const currentButtons = buttons.filter(el =>
            el.getAttribute('aria-label') === '페이지 ' + current);
        const targetButtons = buttons.filter(el =>
            el.getAttribute('aria-label') === '페이지 ' + target);
        const active = buttons.filter(el => el.getAttribute('aria-current') === 'page' &&
            /^페이지 [0-9]+$/.test(el.getAttribute('aria-label') || ''));
        const c = currentButtons.length === 1 ? currentButtons[0] : null;
        const t = targetButtons.length === 1 ? targetButtons[0] : null;
        return {current_matches: currentButtons.length,
                target_matches: targetButtons.length, active_matches: active.length,
                current_verified: !!c && active.length === 1 && active[0] === c,
                target_enabled: !!t && !t.matches(':disabled') &&
                    !t.closest('[aria-disabled="true"]'),
                target_not_current: !!t && t.getAttribute('aria-current') !== 'page'};
    }''', arg={'current': current_page, 'target': target_page})


def prepare_pagination(page, *, check_stopped, timeout=20000, current_page=1, target_page=2):
    """Expose the observed pagination via one ordinary scroll, then wait."""
    import json
    from time import monotonic
    from danawa_rsc import require
    require(type(current_page) is int and type(target_page) is int
            and 1 <= current_page < target_page <= MAX_PREVIEW_PAGE
            and target_page == current_page + 1 and target_page not in GROUP_BOUNDARIES,
            'Unsupported pagination transition')
    check_stopped()
    state = numbered_pagination_state(page, current_page, target_page)
    if state['target_matches'] != 1:
        require(catalog_bottom_snapshot(page, scroll=True)['found'],
                'Catalog list boundary not found')
        check_stopped()
        state = numbered_pagination_state(page, current_page, target_page)
    deadline = monotonic() + timeout / 1000
    while True:
        check_stopped()
        if (state['current_matches'] == 1 and state['target_matches'] == 1
                and state['current_verified'] and state['target_enabled']
                and state['target_not_current']):
            return
        require(monotonic() < deadline,
                'Pagination controls not ready after one catalog scroll; numbered_state='
                + json.dumps(state, sort_keys=True))
        page.wait_for_timeout(250)
        check_stopped()
        state = numbered_pagination_state(page, current_page, target_page)


def prepare_next_group(page, *, check_stopped, timeout=20000,
                       current_page=10, target_page=NEXT_GROUP_PAGE):
    """Resolve the nearest enclosing nav with the observed group button.

    Use the exact native button attributes observed in the DOM, not a
    global accessible-name search across every ancestor nav. Preparation
    never clicks. The caller installs the response listener first.
    """
    import json
    from time import monotonic
    from danawa_rsc import require, CatalogSchemaError
    require(type(current_page) is int and type(target_page) is int and
            target_page in GROUP_BOUNDARIES and current_page == target_page - 1,
            'Unsupported page group transition')
    current = page.locator(
        f'button[aria-label="페이지 {current_page}"][aria-current="page"]:visible')
    target = page.locator(f'button[aria-label="페이지 {target_page}"]:visible')
    # A nested nav may cause filter(has=current) to match multiple
    # ancestors. Select the nearest nav containing the exact group button,
    # and still require a unique current button and unique visible target.
    nav = current.locator(
        f'xpath=ancestor::nav[.//button[@aria-label="{NEXT_GROUP_LABEL}"]][1]')
    forward = nav.locator(f'button[aria-label="{NEXT_GROUP_LABEL}"]:visible')

    def state():
        current_count = current.count()
        nav_count = nav.count() if current_count == 1 else 0
        forward_count = forward.count() if nav_count == 1 else 0
        return {'current_visible_matches': current_count,
                'nearest_nav_matches': nav_count,
                'forward_visible_matches': forward_count,
                'forward_enabled': forward_count == 1 and forward.is_enabled(),
                'target_visible_matches': target.count()}

    check_stopped()
    status = state()
    if not (status['current_visible_matches'] == 1
            and status['nearest_nav_matches'] == 1
            and status['forward_visible_matches'] == 1
            and status['forward_enabled']):
        require(catalog_bottom_snapshot(page, scroll=True)['found'],
                'Catalog list boundary not found')
    deadline = monotonic() + timeout / 1000
    while True:
        check_stopped()
        status = state()
        if (status['current_visible_matches'] == 1
                and status['nearest_nav_matches'] == 1
                and status['forward_visible_matches'] == 1
                and status['forward_enabled']):
            require(status['target_visible_matches'] == 0,
                    'Unexpected next page number already visible')
            check_stopped()
            return forward
        if monotonic() >= deadline:
            # Only bounded, sanitized diagnostics. No fallback click or
            # request replay when the control cannot be resolved.
            status['all_nav_matches'] = page.locator('nav').filter(has=current).count()
            status['global_forward_dom_matches'] = page.locator(
                f'button[aria-label="{NEXT_GROUP_LABEL}"]').count()
            status['global_forward_role_matches'] = page.get_by_role(
                'button', name=NEXT_GROUP_LABEL, exact=True).count()
            status['neighborhood'] = pagination_neighborhood(page)
            check_stopped()
            raise CatalogSchemaError(
                f'Next page group control not ready at page {current_page}; group_state='
                + json.dumps(status, ensure_ascii=True, sort_keys=True))
        page.wait_for_timeout(250)


def pagination_neighborhood(page):
    """Inspect nearby numbered and icon-only controls; never click or emit raw markup."""
    return page.evaluate('''() => {
        const selector = 'button,a,[role="button"],[role="link"]';
        const visible = el => el.getClientRects().length > 0 &&
            getComputedStyle(el).visibility === 'visible';
        const numbered = [...document.querySelectorAll('button[aria-label]')]
            .filter(el => visible(el) && !el.closest('.dnw-catalog-item') &&
                /^페이지 [1-9][0-9]{0,3}$/.test(el.getAttribute('aria-label') || ''));
        const active = numbered.filter(el => el.getAttribute('aria-current') === 'page');
        const missing = reason => ({found: false, reason, controls: []});
        if (numbered.length < 2 || active.length !== 1)
            return missing('numbered_controls_not_unique');
        let scope = numbered[0].parentElement;
        while (scope && !numbered.every(el => scope.contains(el)))
            scope = scope.parentElement;
        const usable = el => el && !['HTML','BODY'].includes(el.tagName);
        const controls = el => [...el.querySelectorAll(selector)]
            .filter(node => !node.closest('.dnw-catalog-item'));
        if (!usable(scope) || controls(scope).length > 40)
            return missing('numbered_scope_not_bounded');
        // Include up to two nearby wrapper levels only if the total remains
        // bounded. This can expose icon-only siblings omitted by snapshot().
        let expanded = 0;
        for (let i=0; i<2; i++) {
            const parent = scope.parentElement;
            if (!usable(parent) || controls(parent).length > 40) break;
            scope = parent;
            expanded++;
        }
        const nodes = controls(scope);
        const numberIndices = numbered.map(el => nodes.indexOf(el));
        const first = Math.min(...numberIndices), last = Math.max(...numberIndices);
        const safeLabel = value => {
            const s = (value || '').trim().replace(/\\s+/g, ' ');
            return /^(?:페이지 [1-9][0-9]{0,3}|[1-9][0-9]{0,3}|(?:다음|이전|첫|처음|마지막)(?:\\s*(?:[1-9][0-9]*\\s*)?(?:페이지|그룹|목록)){0,3}|next(?:\\s+(?:[1-9][0-9]*\\s+)?(?:page|pages|group|block)){0,2}|previous(?:\\s+(?:page|group|block))?|prev|first|last|[<>«»‹›←→]{1,3})$/i.test(s)
                ? s : null;
        };
        return {found: true, expanded_levels: expanded,
            scope_tag: scope.tagName.toLowerCase(),
            numbered_count: numbered.length,
            current_page_label: safeLabel(active[0].getAttribute('aria-label')),
            controls: nodes.map((el, index) => ({
                index, position: index < first ? 'before_numbers' :
                    index > last ? 'after_numbers' : 'within_numbers',
                tag: el.tagName.toLowerCase(), visible: visible(el),
                disabled: el.hasAttribute('disabled') || el.getAttribute('aria-disabled') === 'true',
                label: safeLabel(el.getAttribute('aria-label')),
                title: safeLabel(el.getAttribute('title')),
                text: safeLabel(el.textContent),
                current_page: el.getAttribute('aria-current') === 'page',
                has_label: !!el.getAttribute('aria-label'),
                has_title: !!el.getAttribute('title'),
                has_text: !!el.textContent.trim(),
                svg_count: el.querySelectorAll('svg').length
            }))};
    }''')


def inspect_pagination_end(page, *, check_stopped):
    """Observe the final catalog's visible pagination without selecting a page."""
    check_stopped()
    before = pagination_snapshot(page)
    geometry = catalog_bottom_snapshot(page, scroll=True)
    from danawa_rsc import require
    require(geometry['found'], 'Catalog list boundary not found')
    samples = []
    for delay in (250, 750, 1500):
        page.wait_for_timeout(delay)
        check_stopped()
        samples.append({'wait_ms': delay, **pagination_snapshot(page)})
    check_stopped()
    neighborhood = pagination_neighborhood(page)
    check_stopped()
    return {'before': before, 'scroll_geometry': geometry, 'after_samples': samples,
            'neighborhood': neighborhood, 'pagination_clicks': 0}
