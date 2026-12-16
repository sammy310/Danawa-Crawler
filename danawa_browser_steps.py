"""Ordinary catalog UI actions and post-action DOM parity checks."""

SORT_LABELS = {'BEST': '인기상품순', 'NEW': '신상품순'}
SIZE_LABEL = '페이지당 아이템 개수'
MAX_PREVIEW_PAGE = 10
PRIMARY_TITLE_SELECTOR = ('#productListArea .dnw-product-list > .dnw-catalog-item > '
                          '.dnw-product-list-item > .dnw-product-info '
                          '[data-testid="ProductListTitle"] a[href]')


def apply_action(page, action):
    if action == 'new':
        page.get_by_role('tab', name=SORT_LABELS['NEW'], exact=True).click()
    elif action == 'size90':
        page.get_by_label(SIZE_LABEL, exact=True).select_option('90')
    elif action in tuple(f'page{n}' for n in range(2, MAX_PREVIEW_PAGE + 1)):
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
            return /^(?:[0-9]{1,4}|[0-9]{1,4}\\s*페이지|페이지\\s*[0-9]{1,4}|(?:다음|이전|첫|마지막|현재)\\s*(?:페이지)?|더\\s*보기|상품\\s*더\\s*보기|next(?: page)?|previous(?: page)?|page\\s*[0-9]{1,4})$/i.test(s)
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


def prepare_pagination(page, *, check_stopped, timeout=20000, current_page=1, target_page=2):
    """Expose the observed pagination via one ordinary scroll, then wait."""
    from time import monotonic
    from danawa_rsc import require
    require(type(current_page) is int and type(target_page) is int
            and 1 <= current_page < target_page <= MAX_PREVIEW_PAGE and target_page == current_page + 1,
            'Unsupported pagination transition')
    current = page.get_by_role('button', name=f'페이지 {current_page}', exact=True)
    target = page.get_by_role('button', name=f'페이지 {target_page}', exact=True)
    check_stopped()
    if target.count() != 1 or not target.is_visible():
        require(catalog_bottom_snapshot(page, scroll=True)['found'],
                'Catalog list boundary not found')
    deadline = monotonic() + timeout / 1000
    while True:
        check_stopped()
        if current.count() == 1 and target.count() == 1:
            if (current.is_visible() and target.is_visible() and target.is_enabled()
                    and current.get_attribute('aria-current') == 'page'
                    and target.get_attribute('aria-current') != 'page'):
                check_stopped()
                return
        require(monotonic() < deadline,
                'Pagination controls not ready after one catalog scroll')
        page.wait_for_timeout(250)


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
    return {'before': before, 'scroll_geometry': geometry, 'after_samples': samples,
            'pagination_clicks': 0}
