"""Ordinary catalog UI actions and post-action DOM parity checks."""

SORT_LABELS = {'BEST': '인기상품순', 'NEW': '신상품순'}
SIZE_LABEL = '페이지당 아이템 개수'
PRIMARY_TITLE_SELECTOR = ('#productListArea .dnw-product-list > .dnw-catalog-item > '
                          '.dnw-product-list-item > .dnw-product-info '
                          '[data-testid="ProductListTitle"] a[href]')


def apply_action(page, action):
    if action == 'new':
        page.get_by_role('tab', name=SORT_LABELS['NEW'], exact=True).click()
    elif action == 'size90':
        page.get_by_label(SIZE_LABEL, exact=True).select_option('90')
    elif action in ('page2', 'page3', 'page4'):
        page.get_by_role('button', name=f'페이지 {action[-1]}', exact=True).click()
    else:
        raise ValueError('Unsupported browser action')


def wait_for_catalog_dom(page, sort, size, product_ids, timeout=20000, *, page_number=None):
    """Require visible representative IDs in response order and matching UI."""
    page.wait_for_function('''({sortLabel, sizeLabel, size, ids, selector, pageNumber}) => {
        const visible = el => el.getClientRects().length > 0 &&
            getComputedStyle(el).visibility === 'visible';
        const tabs = [...document.querySelectorAll('[role="tab"][aria-selected="true"]')]
            .filter(el => visible(el) && el.textContent.trim() === sortLabel);
        const sizes = [...document.querySelectorAll('select[aria-label]')]
            .filter(el => visible(el) && el.getAttribute('aria-label') === sizeLabel);
        if (tabs.length !== 1 || sizes.length !== 1 || sizes[0].value !== String(size)) return false;
        if (pageNumber !== null) {
            const active = [...document.querySelectorAll('button[aria-current="page"]')]
                .filter(el => visible(el) && /^페이지 [0-9]+$/.test(el.getAttribute('aria-label') || ''));
            if (active.length !== 1 || active[0].getAttribute('aria-label') !== '페이지 ' + pageNumber)
                return false;
        }
        const links = [...document.querySelectorAll(selector)].filter(visible);
        const actual = links.map(a => {
            const url = new URL(a.href);
            return url.origin === 'https://prod.danawa.com' && url.pathname === '/info/'
                ? url.searchParams.get('pcode') : null;
        });
        return actual.length === ids.length && actual.every((id, i) => id === ids[i]);
    }''', arg={'sortLabel': SORT_LABELS[sort], 'sizeLabel': SIZE_LABEL,
                'size': size, 'ids': [str(code) for code in product_ids],
                'selector': PRIMARY_TITLE_SELECTOR, 'pageNumber': page_number}, timeout=timeout)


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
            and 1 <= current_page < target_page <= 4 and target_page == current_page + 1,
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
