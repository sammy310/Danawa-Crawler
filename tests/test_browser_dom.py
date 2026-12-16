"""Optional offline Chromium fixture; no navigation or real HTTP requests."""
import os
import unittest
from danawa_browser_readiness import (CatalogActivity, MIN_SETTLE, ui_snapshot,
                                      wait_initial_ready)

from danawa_browser_steps import (apply_action, wait_for_catalog_dom, pagination_snapshot,
                                  catalog_bottom_snapshot, prepare_pagination, catalog_dom_report,
                                  pagination_neighborhood, prepare_next_group, numbered_pagination_state)

HTML = '''<base href="https://prod.danawa.com/">
<button role="tab" aria-selected="true">인기상품순</button>
<button role="tab" aria-selected="false">신상품순</button>
<select aria-label="페이지당 아이템 개수"><option>30</option><option>90</option></select>
<button aria-label="페이지 1" aria-current="page">1</button>
<button id="second" aria-label="페이지 2">2</button>
<section id="productListArea"><div class="dnw-product-list"></div></section><script>
function render(ids) {
    document.querySelector('.dnw-product-list').innerHTML = ids.map(id =>
        '<div class="dnw-catalog-item"><div class="dnw-product-list-item">'
        + '<div class="dnw-product-info"><div data-testid="ProductListTitle">'
        + '<a href="/info/?pcode=' + id + '">Product</a></div></div></div></div>').join('')
        + '<div class="extra"><div class="dnw-catalog-item"><div class="dnw-product-list-item">'
        + '<div class="dnw-product-info"><div data-testid="ProductListTitle">'
        + '<a href="/info/?pcode=999">Extra</a></div></div></div></div></div>';
}
render([1,2]);
const tabs=document.querySelectorAll('[role=tab]');
tabs[1].onclick=()=>{
    tabs[0].setAttribute('aria-selected','false');
    tabs[1].setAttribute('aria-selected','true');
    setTimeout(()=>render([3,4]),100);
};
document.querySelector('select').onchange=()=>render([5,6,7]);
document.querySelector('#second').onclick=()=>{
    document.querySelector('[aria-label="페이지 1"]').removeAttribute('aria-current');
    document.querySelector('#second').setAttribute('aria-current','page');
    render([8,9]);
};
</script>'''


@unittest.skipUnless(os.getenv('DANAWA_TEST_BROWSER') == '1',
                     'optional offline Chromium fixture')
class BrowserDomFixtureTests(unittest.TestCase):
    def test_actions_and_response_order(self):
        from playwright.sync_api import sync_playwright, TimeoutError
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                for action, sort, size, ids in [
                    ('new', 'NEW', 30, [3, 4]),
                    ('size90', 'BEST', 90, [5, 6, 7]),
                    ('page2', 'BEST', 30, [8, 9]),
                ]:
                    with self.subTest(action=action):
                        context = browser.new_context(service_workers='block', offline=True)
                        try:
                            page = context.new_page()
                            page.route('**/*', lambda route: route.abort())
                            page.set_content(HTML)
                            wait_for_catalog_dom(page, 'BEST', 30, [1, 2])
                            apply_action(page, action)
                            wait_for_catalog_dom(page, sort, size, ids,
                                                 page_number=2 if action == 'page2' else None)
                            if action == 'page2':
                                with self.assertRaises(TimeoutError):
                                    wait_for_catalog_dom(page, sort, size, ids, timeout=200,
                                                         page_number=1)
                            with self.assertRaises(TimeoutError):
                                wait_for_catalog_dom(page, sort, size, list(reversed(ids)), timeout=200)
                        finally:
                            context.close()
            finally:
                browser.close()


    def test_pagination_snapshot_only_reports_visible_safe_controls(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                context = browser.new_context(service_workers='block', offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.abort())
                    page.set_content('''<button aria-label="2페이지">2</button>
                        <button aria-current="page">1</button>
                        <button hidden>3</button>
                        <a href="https://example.org/private-token">private-token</a>
                        <button class="pagination-item" aria-label="private-label">private-text</button>''')
                    report = pagination_snapshot(page)
                    self.assertEqual(len(report['controls']), 3)
                    self.assertEqual(report['controls'][0]['label'], '2페이지')
                    self.assertEqual(report['controls'][1]['current'], 'page')
                    self.assertTrue(report['controls'][2]['pagination_marker'])
                    self.assertNotIn('private', str(report))
                finally:
                    context.close()
            finally:
                browser.close()


    def test_catalog_bottom_scroll_and_product_controls_excluded(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                context = browser.new_context(service_workers='block', offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.abort())
                    page.set_content('''<section id="productListArea">
                        <div class="dnw-product-list" style="height:3000px">
                        <div class="dnw-catalog-item"><button>2</button>
                        <button>1788</button></div></div>
                        <nav><button aria-label="2페이지">2</button></nav>
                        </section><div style="height:1000px"></div>''')
                    before = catalog_bottom_snapshot(page)
                    self.assertTrue(before['found'])
                    self.assertEqual(before['scroll_y'], 0)
                    catalog_bottom_snapshot(page, scroll=True)
                    after = catalog_bottom_snapshot(page)
                    self.assertGreater(after['scroll_y'], 0)
                    self.assertEqual(len(pagination_snapshot(page)['controls']), 1)
                    self.assertEqual(pagination_snapshot(page)['controls'][0]['label'], '2페이지')
                finally:
                    context.close()
            finally:
                browser.close()


    def test_scroll_reveals_labeled_pagination(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                context = browser.new_context(service_workers='block', offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.abort())
                    page.set_content('''<section id="productListArea">
                      <div class="dnw-product-list" style="height:3000px"></div>
                      <nav id="paging"></nav></section><div style="height:1000px"></div>
                      <script>window.addEventListener('scroll', () => {
                        document.querySelector('#paging').innerHTML =
                          '<button aria-label="페이지 1" aria-current="page">1</button>'
                          + '<button aria-label="페이지 2">2</button>';
                      }, {once:true});</script>''')
                    self.assertEqual(page.get_by_role('button', name='페이지 2', exact=True).count(), 0)
                    prepare_pagination(page, check_stopped=lambda: None, timeout=3000)
                    self.assertTrue(page.get_by_role('button', name='페이지 2', exact=True).is_visible())
                    self.assertGreater(catalog_bottom_snapshot(page)['scroll_y'], 0)
                finally:
                    context.close()
            finally:
                browser.close()


    def test_initial_readiness_waits_for_delayed_ui_handler(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                context = browser.new_context(service_workers='block', offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.abort())
                    page.set_content('''<base href="https://prod.danawa.com/">
                      <button role="tab" aria-selected="true">인기상품순</button>
                      <button role="tab" aria-selected="false" id="new">신상품순</button>
                      <select aria-label="페이지당 아이템 개수"><option>30</option></select>
                      <section id="productListArea"><div class="dnw-product-list"></div></section>
                      <script>
                      document.querySelector('.dnw-product-list').innerHTML =
                        Array.from({length:30}, (_,i) =>
                          '<div class="dnw-catalog-item"><div class="dnw-product-list-item">'
                          + '<div class="dnw-product-info"><div data-testid="ProductListTitle">'
                          + '<a href="/info/?pcode=' + (i+1) + '">Product</a>'
                          + '</div></div></div></div>').join('');
                      setTimeout(() => {
                        const list = document.querySelector('.dnw-product-list');
                        for (let i=31; i<=42; i++) {
                          const item = list.firstElementChild.cloneNode(true);
                          item.querySelector('a').href = '/info/?pcode=' + i;
                          list.insertBefore(item, list.children[1]);
                        }
                        document.querySelector('#new').onclick = () => {
                          document.querySelector('[aria-selected="true"]').setAttribute('aria-selected','false');
                          document.querySelector('#new').setAttribute('aria-selected','true');
                        };
                      }, 800);
                      </script>''')
                    baseline = tuple(map(str, range(1, 31)))
                    state = wait_initial_ready(page, CatalogActivity(), baseline_ids=baseline,
                                               check_stopped=lambda: None, timeout=5000)
                    self.assertEqual(state['primary_titles'], 42)
                    self.assertEqual(state['extra_titles'], 12)
                    self.assertTrue(state['baseline_order_verified'])
                    page.evaluate("document.querySelector('.dnw-product-list').appendChild(document.querySelector('.dnw-product-list').firstElementChild.cloneNode(true))")
                    self.assertFalse(ui_snapshot(page, baseline)['baseline_order_verified'])
                    self.assertGreaterEqual(state['stable_ui_seconds'], MIN_SETTLE)
                    apply_action(page, 'new')
                    self.assertEqual(page.get_by_role('tab', name='신상품순').get_attribute(
                        'aria-selected'), 'true')
                finally:
                    context.close()
            finally:
                browser.close()


    def test_sequential_page3_through_page10_controls_and_current_page(self):
        from playwright.sync_api import sync_playwright, TimeoutError
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                context = browser.new_context(service_workers='block', offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.abort())
                    page.set_content(HTML)
                    page.evaluate('''() => {
                        const second = document.querySelector('#second');
                        for (const n of [3,4,5,6,7,8,9,10]) {
                            const button = document.createElement('button');
                            button.setAttribute('aria-label', '페이지 ' + n);
                            button.textContent = n;
                            second.parentNode.insertBefore(button, second.nextSibling);
                            button.onclick = () => {
                                document.querySelector('button[aria-current="page"]').removeAttribute('aria-current');
                                button.setAttribute('aria-current','page');
                                render([n*10,n*10+1]);
                            };
                        }
                    }''')
                    apply_action(page, 'page2')
                    for n in range(3,11):
                        prepare_pagination(page, check_stopped=lambda: None,
                                           current_page=n-1, target_page=n, timeout=3000)
                        apply_action(page, f'page{n}')
                        wait_for_catalog_dom(page, 'BEST', 30, [n*10,n*10+1],
                                             page_number=n, timeout=3000)
                        with self.assertRaises(TimeoutError):
                            wait_for_catalog_dom(page, 'BEST', 30, [n*10,n*10+1],
                                                 page_number=n-1, timeout=200)
                finally:
                    context.close()
            finally:
                browser.close()


    def test_response_parity_with_extra_titles_rejects_missing_duplicate_wrong_order(self):
        from playwright.sync_api import sync_playwright, TimeoutError
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                context = browser.new_context(service_workers='block', offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.abort())
                    page.set_content(HTML)
                    page.get_by_label('페이지당 아이템 개수', exact=True).select_option('90')
                    expected = list(range(1, 91))
                    extras = list(range(1001, 1016))
                    actual = expected[:20] + extras + expected[20:]
                    page.evaluate('(ids) => render(ids)', actual)
                    with self.assertRaises(TimeoutError):
                        wait_for_catalog_dom(page, 'BEST', 90, expected, timeout=200)
                    report = wait_for_catalog_dom(page, 'BEST', 90, expected,
                                                  allow_extra_titles=True, page_number=1)
                    self.assertEqual(report['match_mode'], 'ordered_response_with_extra_titles')
                    self.assertEqual((report['actual_titles'], report['matched_titles'],
                                      report['extra_titles']), (105, 90, 15))
                    self.assertTrue(report['page_indicator_verified'])
                    for ids, field in (
                        (actual[:-1], 'missing_titles'),
                        (actual + [1], 'duplicate_expected_titles'),
                        ([2,1] + actual[2:], 'response_order_verified'),
                    ):
                        page.evaluate('(ids) => render(ids)', ids)
                        report = catalog_dom_report(page, 'BEST', 90, expected)
                        if field == 'response_order_verified':
                            self.assertFalse(report[field])
                        else:
                            self.assertGreater(report[field], 0)
                        with self.assertRaises(TimeoutError):
                            wait_for_catalog_dom(page, 'BEST', 90, expected, timeout=200,
                                                 allow_extra_titles=True)
                    page.evaluate('(ids) => render(ids)', actual)
                    with self.assertRaises(TimeoutError):
                        wait_for_catalog_dom(page, 'BEST', 90, expected, timeout=200,
                                             allow_extra_titles=True, page_number=2)
                    # Reproduce live 105 titles: 90 canonical response links
                    # plus 15 unrelated noncanonical links.
                    page.evaluate("""() => {
                        const links = document.querySelectorAll(
                            '#productListArea .dnw-product-list > .dnw-catalog-item a');
                        for (let i=20; i<35; i++) {
                            links[i].href = i < 25 ? 'https://example.org/offer'
                                : i < 30 ? 'https://prod.danawa.com/other/'
                                : 'https://prod.danawa.com/info/';
                        }
                    }""")
                    report = wait_for_catalog_dom(page, 'BEST', 90, expected,
                                                  allow_extra_titles=True, page_number=1)
                    self.assertEqual((report['actual_titles'], report['matched_titles'],
                                      report['invalid_links']), (105, 90, 15))
                    self.assertEqual(report['invalid_link_reasons'],
                                     {'other_origin': 5, 'other_path': 5, 'pcode_count': 5})
                    self.assertEqual(report['ambiguous_expected_links'], 0)
                    with self.assertRaises(TimeoutError):
                        wait_for_catalog_dom(page, 'BEST', 90, expected, timeout=200)
                    # Even with every expected ID still visible, reject
                    # an extra malformed link explicitly claiming one.
                    page.evaluate("""() => {
                        document.querySelectorAll(
                            '#productListArea .dnw-product-list > .dnw-catalog-item a')[20]
                            .href = 'https://example.org/info/?pcode=1';
                    }""")
                    report = catalog_dom_report(page, 'BEST', 90, expected)
                    self.assertTrue(report['response_order_verified'])
                    self.assertEqual(report['ambiguous_expected_links'], 1)
                    with self.assertRaises(TimeoutError):
                        wait_for_catalog_dom(page, 'BEST', 90, expected, timeout=200,
                                             allow_extra_titles=True)
                    page.evaluate('(ids) => render(ids)', actual)
                    page.evaluate("""() => {
                        document.querySelector('#productListArea .dnw-product-list > .dnw-catalog-item a')
                            .href = 'https://example.org/info/?pcode=1';
                    }""")
                    self.assertEqual(catalog_dom_report(page, 'BEST', 90, expected)['invalid_links'], 1)
                    with self.assertRaises(TimeoutError):
                        wait_for_catalog_dom(page, 'BEST', 90, expected, timeout=200,
                                             allow_extra_titles=True)
                    page.evaluate('(ids) => render(ids)', expected)
                    report = wait_for_catalog_dom(page, 'BEST', 90, expected,
                                                  allow_extra_titles=True)
                    self.assertEqual(report['match_mode'], 'exact')
                finally:
                    context.close()
            finally:
                browser.close()


    def test_pagination_neighborhood_includes_unlabeled_icon_without_raw_text(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                context = browser.new_context(service_workers='block', offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.abort())
                    page.set_content('''<main><nav>
                      <button disabled><svg width="16" height="16"></svg></button>
                      <div><button aria-label="페이지 9">9</button>
                      <button aria-label="페이지 10" aria-current="page">10</button></div>
                      <button><svg width="16" height="16"></svg></button>
                      <button aria-label="private-marker" title="private-title">private-text</button>
                      </nav></main>''')
                    report = pagination_neighborhood(page)
                    self.assertTrue(report['found'])
                    self.assertEqual(report['current_page_label'], '페이지 10')
                    self.assertEqual(report['numbered_count'], 2)
                    after = [c for c in report['controls'] if c['position'] == 'after_numbers']
                    self.assertEqual(len(after), 2)
                    self.assertTrue(after[0]['visible'])
                    self.assertEqual(after[0]['svg_count'], 1)
                    self.assertFalse(after[0]['has_label'])
                    self.assertNotIn('private', str(report))
                    page.evaluate("document.querySelector('[aria-current]').removeAttribute('aria-current')")
                    self.assertFalse(pagination_neighborhood(page)['found'])
                finally:
                    context.close()
            finally:
                browser.close()


    def test_group_boundary_control_is_scoped_and_does_not_click_during_prepare(self):
        from playwright.sync_api import sync_playwright
        from danawa_rsc import CatalogSchemaError
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                context = browser.new_context(service_workers='block', offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.abort())
                    page.set_content('''<nav id="outer"><nav id="inner">
                      <button aria-label="페이지 9">9</button>
                      <button aria-label="페이지 10" aria-current="page">10</button>
                      <button aria-label="다음 페이지 그룹" id="forward"><svg width="16" height="16"></svg></button>
                      </nav></nav><button aria-label="다음 페이지 그룹" id="other">Other</button>
                      <script>window.clicks=0;
                      document.querySelector('#forward').onclick=()=>{
                        window.clicks++;
                        document.querySelector('#inner').innerHTML='<button aria-label="페이지 11" aria-current="page">11</button>';
                      };
                      document.querySelector('#other').onclick=()=>{window.clicks+=100;};
                      </script>''')
                    self.assertEqual(page.locator('nav').filter(
                        has=page.get_by_role('button', name='페이지 10', exact=True)).count(), 2)
                    control = prepare_next_group(page, check_stopped=lambda: None, timeout=1000)
                    self.assertEqual(page.evaluate('window.clicks'), 0)
                    self.assertEqual(control.get_attribute('id'), 'forward')
                    control.click()
                    self.assertEqual(page.evaluate('window.clicks'), 1)
                    self.assertEqual(page.get_by_role('button', name='페이지 11').get_attribute(
                        'aria-current'), 'page')
                    with self.assertRaises(CatalogSchemaError):
                        prepare_next_group(page, check_stopped=lambda: None,
                                           current_page=30, target_page=31)
                finally:
                    context.close()
            finally:
                browser.close()


    def test_group_boundary_ambiguous_or_disabled_controls_stop_without_click(self):
        from playwright.sync_api import sync_playwright
        from danawa_rsc import CatalogSchemaError
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                context = browser.new_context(service_workers='block', offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.abort())
                    for buttons, expected in (
                        ('<button aria-label="다음 페이지 그룹">Next</button>' * 2,
                         '"forward_visible_matches": 2'),
                        ('<button aria-label="다음 페이지 그룹" disabled>Next</button>',
                         '"forward_enabled": false'),
                    ):
                        with self.subTest(expected=expected):
                            page.set_content('''<section id="productListArea">
                              <div class="dnw-product-list" style="height:1000px"></div>
                              <nav><button aria-label="페이지 9">9</button>
                              <button aria-label="페이지 10" aria-current="page">10</button>'''
                              + buttons + '''</nav></section><script>
                              window.clicks=0;
                              document.addEventListener('click',()=>window.clicks++);
                              </script>''')
                            with self.assertRaises(CatalogSchemaError) as error:
                                prepare_next_group(page, check_stopped=lambda: None, timeout=100)
                            self.assertIn('group_state=', str(error.exception))
                            self.assertIn(expected, str(error.exception))
                            self.assertEqual(page.evaluate('window.clicks'), 0)
                finally:
                    context.close()
            finally:
                browser.close()


    def test_second_group_numbered_actions_and_second_boundary(self):
        from playwright.sync_api import sync_playwright
        from danawa_rsc import CatalogSchemaError
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                context = browser.new_context(service_workers='block', offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.abort())
                    page.set_content('''<nav id="pagination"></nav>
                      <script>
                      window.clicks = [];
                      const nav = document.querySelector('#pagination');
                      function group(start) {
                        nav.innerHTML = '';
                        for (let n=start; n<start+10; n++) {
                          const b = document.createElement('button');
                          b.setAttribute('aria-label','페이지 '+n);
                          b.textContent = n;
                          if (n===start) b.setAttribute('aria-current','page');
                          b.onclick = () => {
                            window.clicks.push(n);
                            nav.querySelector('[aria-current]').removeAttribute('aria-current');
                            b.setAttribute('aria-current','page');
                          };
                          nav.appendChild(b);
                        }
                        const next = document.createElement('button');
                        next.setAttribute('aria-label','다음 페이지 그룹');
                        next.textContent = 'Next';
                        next.onclick = () => { window.clicks.push(start+10); group(start+10); };
                        nav.appendChild(next);
                      }
                      group(11);
                      </script>''')
                    for n in range(12,21):
                        prepare_pagination(page, check_stopped=lambda: None,
                                           current_page=n-1, target_page=n, timeout=1000)
                        apply_action(page, f'page{n}')
                        self.assertEqual(page.get_by_role('button', name=f'페이지 {n}').get_attribute(
                            'aria-current'), 'page')
                    with self.assertRaises(CatalogSchemaError):
                        prepare_pagination(page, check_stopped=lambda: None,
                                           current_page=20, target_page=21)
                    with self.assertRaises(ValueError):
                        apply_action(page, 'page21')
                    control = prepare_next_group(page, check_stopped=lambda: None,
                                                 current_page=20, target_page=21, timeout=1000)
                    self.assertEqual(page.evaluate('window.clicks'), list(range(12,21)))
                    control.click()
                    self.assertEqual(page.evaluate('window.clicks'), list(range(12,22)))
                    self.assertEqual(page.get_by_role('button', name='페이지 21').get_attribute(
                        'aria-current'), 'page')
                    for n in range(22,31):
                        prepare_pagination(page, check_stopped=lambda: None,
                                           current_page=n-1, target_page=n, timeout=1000)
                        apply_action(page, f'page{n}')
                    self.assertEqual(page.evaluate('window.clicks'), list(range(12,31)))
                    self.assertEqual(page.get_by_role('button', name='페이지 30').get_attribute(
                        'aria-current'), 'page')
                    with self.assertRaises(CatalogSchemaError):
                        prepare_next_group(page, check_stopped=lambda: None,
                                           current_page=30, target_page=31)
                finally:
                    context.close()
            finally:
                browser.close()


    def test_numbered_state_rejects_ambiguity_disabled_and_wrong_current(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            options = {'headless': True}
            executable = os.getenv('DANAWA_TEST_BROWSER_EXECUTABLE')
            if executable:
                options['executable_path'] = executable
            browser = pw.chromium.launch(**options)
            try:
                context = browser.new_context(service_workers='block', offline=True)
                try:
                    page = context.new_page()
                    page.route('**/*', lambda route: route.abort())
                    page.set_content('''<nav>
                      <button aria-label="페이지 1" aria-current="page">1</button>
                      <button aria-label="페이지 2" id="next">2</button>
                      </nav>''')
                    self.assertTrue(numbered_pagination_state(page,1,2)['target_enabled'])
                    self.assertTrue(numbered_pagination_state(page,1,2)['current_verified'])
                    page.evaluate("document.querySelector('#next').disabled=true")
                    self.assertFalse(numbered_pagination_state(page,1,2)['target_enabled'])
                    page.evaluate("document.querySelector('#next').disabled=false")
                    page.evaluate("document.querySelector('nav').append(document.querySelector('#next').cloneNode(true))")
                    self.assertEqual(numbered_pagination_state(page,1,2)['target_matches'], 2)
                    page.evaluate("document.querySelector('nav').lastElementChild.remove()")
                    page.evaluate("document.querySelector('[aria-current]').removeAttribute('aria-current')")
                    self.assertFalse(numbered_pagination_state(page,1,2)['current_verified'])
                finally:
                    context.close()
            finally:
                browser.close()
