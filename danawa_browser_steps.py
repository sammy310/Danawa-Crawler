"""Ordinary catalog UI actions and post-action DOM parity checks."""

SORT_LABELS = {'BEST': '인기상품순', 'NEW': '신상품순'}
SIZE_LABEL = '페이지당 아이템 개수'


def apply_action(page, action):
    if action == 'new':
        page.get_by_role('tab', name=SORT_LABELS['NEW'], exact=True).click()
    elif action == 'size90':
        page.get_by_label(SIZE_LABEL, exact=True).select_option('90')
    elif action == 'page2':
        # The live pagination locator is not yet verified. Require exactly
        # one ordinary accessible control; never guess or send a direct POST.
        target = page.get_by_role('button', name='2', exact=True).or_(
            page.get_by_role('link', name='2', exact=True))
        target.click()
    else:
        raise ValueError('Unsupported browser action')


def wait_for_catalog_dom(page, sort, size, product_ids, timeout=20000):
    """Require visible representative IDs in response order and matching UI."""
    page.wait_for_function('''({sortLabel, sizeLabel, size, ids}) => {
        const visible = el => el.getClientRects().length > 0 &&
            getComputedStyle(el).visibility === 'visible';
        const tabs = [...document.querySelectorAll('[role="tab"][aria-selected="true"]')]
            .filter(el => visible(el) && el.textContent.trim() === sortLabel);
        const sizes = [...document.querySelectorAll('select[aria-label]')]
            .filter(el => visible(el) && el.getAttribute('aria-label') === sizeLabel);
        if (tabs.length !== 1 || sizes.length !== 1 || sizes[0].value !== String(size)) return false;
        const links = [...document.querySelectorAll(
            '.dnw-product-list .dnw-product-info [data-testid="ProductListTitle"] a[href]')]
            .filter(visible);
        const actual = links.map(a => {
            const url = new URL(a.href);
            return url.origin === 'https://prod.danawa.com' && url.pathname === '/info/'
                ? url.searchParams.get('pcode') : null;
        });
        return actual.length === ids.length && actual.every((id, i) => id === ids[i]);
    }''', arg={'sortLabel': SORT_LABELS[sort], 'sizeLabel': SIZE_LABEL,
                'size': size, 'ids': [str(code) for code in product_ids]}, timeout=timeout)
