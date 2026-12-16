"""Transport-independent catalog collection plan and offline HAR provider.

No network requests, request replay, authentication or production history writes.
A future documented/authorized provider can implement the same PageProvider
contract after independent access and data equivalence verification.
"""
import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import parse_qs, urlsplit

from danawa_rsc import CatalogPage, CatalogSchemaError, parse_catalog, require
from danawa_rsc_csv import preview_rows
from danawa_rsc_preview import catalog_responses, load_capture


LEGACY_PAGE_SIZE = 90
# Only categories directly verified in the supplied browser observations.
OBSERVED_CODES = {
    '112747': '747', '112752': '752', '112760': '760', '112753': '753',
    '112751': '751', '112763': '763', '112777': '777', '11236855': '36855',
    '112775': '775', '112757': '757', '11252452': '52452', '11252453': '52453',
    '11252571': '52571', '11252451': '38749', '112782': '782',
    '112787': '787', '112758': '758',
}
# The unfiltered Speaker UI was observed with this option enabled.
# Do not accept either value indiscriminately or change outgoing requests.
MULTI_CATEGORY_BASELINE = {'11252452': 'Y'}


@dataclass(frozen=True)
class CategorySpec:
    name: str
    category_id: str
    best_page_cap: int


@dataclass(frozen=True, order=True)
class PageKey:
    category_id: str
    sort: str
    page: int
    size: int


@dataclass(frozen=True)
class PageObservation:
    key: PageKey
    page: CatalogPage


class PageProvider(Protocol):
    def fetch(self, key: PageKey) -> PageObservation:
        """Return an observation for exactly the requested category/sort/page."""
        ...


class MissingObservation(CatalogSchemaError):
    """An offline capture needed by the collection plan is missing."""


def category_id(url):
    parts = urlsplit(url)
    require(parts.scheme == 'https' and parts.netloc == 'prod.danawa.com'
            and parts.path == '/list/' and not parts.fragment,
            'Unexpected category URL')
    query = parse_qs(parts.query, keep_blank_values=True, strict_parsing=True)
    require(set(query) == {'cate'} and len(query['cate']) == 1,
            'Unexpected category query')
    code = query['cate'][0]
    require(re.fullmatch('[0-9]+', code) is not None, 'Invalid category ID')
    return code


def read_categories(path):
    categories = {}
    seen_ids = set()
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        for row in csv.reader(f, skipinitialspace=True, strict=True):
            if not row or row[0].lstrip().startswith('//'):
                continue
            require(len(row) == 3, 'Invalid category configuration')
            name, url, cap = (s.strip() for s in row)
            require(re.fullmatch('[A-Za-z][A-Za-z0-9]*', name) is not None
                    and re.fullmatch('[1-9][0-9]*', cap) is not None,
                    'Invalid category configuration')
            code = category_id(url)
            require(name not in categories and code not in seen_ids,
                    'Duplicate category configuration')
            categories[name] = CategorySpec(name, code, int(cap))
            seen_ids.add(code)
    require(bool(categories), 'Empty category configuration')
    return categories


def request_key(request, *, category_codes=None):
    # Explicit mappings are for offline evidence validation only; existing
    # callers continue to use the reviewed, fixed registry.
    mappings = OBSERVED_CODES if category_codes is None else category_codes
    require(request.get('method') == 'POST', 'Unexpected capture method')
    code = category_id(request.get('url', ''))
    try:
        args = json.loads(request['postData']['text'])
    except (KeyError, TypeError, ValueError) as exc:
        raise CatalogSchemaError('Invalid captured action arguments') from exc
    require(isinstance(args, list) and len(args) == 1 and isinstance(args[0], dict),
            'Unexpected captured action arguments')
    args = args[0]
    sort, page, size = (args.get(k) for k in ('sortMethod', 'page', 'listCount'))
    require(sort in ('NEW', 'BEST') and type(page) is int and page > 0
            and type(size) is int and size in (30, 90), 'Unsupported captured page key')
    require(args.get('viewMethod') == 'LIST', 'Unexpected captured view')
    require(code in mappings and args.get('categoryCode') == mappings[code],
            'Category mapping not yet verified')
    # Do not mix filtered snapshots with the legacy unfiltered collection.
    filters = ('searchMaker', 'searchBrand', 'searchAttributeValue',
               'priceRangeMinPrice', 'priceRangeMaxPrice', 'innerSearchKeyword',
               'innerDetailSearchKeyword', 'registerDateRange', 'sDiscountProductRate',
               'finderAttributeValue', 'bGamingNotebookFinderCategory')
    require(all(args.get(k) in (None, '', '$undefined') for k in filters),
            'Filtered capture is not a baseline observation')
    require(args.get('zeroPriceYN') == 'Y' and args.get('addDelivery') == 'N'
            and args.get('bSearchOptionMultiCategoryYN') == MULTI_CATEGORY_BASELINE.get(code, 'N')
            and args.get('sCompanyCategoryYN') == 'N',
            'Captured options differ from baseline')
    return PageKey(code, sort, page, size)


class CaptureProvider:
    def __init__(self):
        self._pages = {}

    def add(self, observation):
        key = observation.key
        page = observation.page
        require(page.page == key.page and page.page_size == key.size,
                'Observation does not match page key')
        previous = self._pages.get(key)
        require(previous is None or previous == observation,
                'Conflicting observations for one page; select one capture batch')
        self._pages[key] = observation

    def add_har(self, path, *, repair_mojibake=False):
        har = json.loads(load_capture(path))
        entries = har['log']['entries']
        candidates = list(catalog_responses(har))
        require(bool(candidates), 'No catalog response in capture')
        pending = CaptureProvider()
        pending._pages.update(self._pages)
        for index, body in candidates:
            key = request_key(entries[index]['request'])
            page = parse_catalog(body, repair_mojibake=repair_mojibake,
                                 expected_page=key.page, expected_size=key.size)
            pending.add(PageObservation(key, page))
        # Do not leave partial state if any response in the capture is invalid.
        self._pages = pending._pages

    def fetch(self, key):
        if key not in self._pages:
            raise MissingObservation(f'Missing {key.sort} page {key.page} size {key.size}')
        return self._pages[key]

    def keys(self):
        return tuple(sorted(self._pages))


def checked_page(provider, key):
    obs = provider.fetch(key)
    require(obs.key == key and obs.page.page == key.page
            and obs.page.page_size == key.size, 'Provider returned a different page')
    page = obs.page
    require(page.total_count > 0 and page.total_pages ==
            (page.total_count + key.size - 1) // key.size and
            1 <= page.page <= page.total_pages and
            len(page.products) == min(key.size, page.total_count - (key.page - 1) * key.size),
            'Incomplete or inconsistent collection page')
    require(len({p.code for p in page.products}) == len(page.products),
            'Duplicate representative within page')
    return page


def required_key(spec, sort, page):
    return PageKey(spec.category_id, sort, page, LEGACY_PAGE_SIZE)


def inspect_plan(spec, provider):
    """Inventory only; missing first BEST page means the tail is not known."""
    keys = set(provider.keys())
    new_key, best_key = required_key(spec, 'NEW', 1), required_key(spec, 'BEST', 1)
    known = [new_key, best_key]
    tail_known = best_key in keys
    if tail_known:
        first = checked_page(provider, best_key)
        known.extend(required_key(spec, 'BEST', n) for n in
                     range(2, min(spec.best_page_cap, first.total_pages) + 1))
    missing = [key for key in known if key not in keys]
    return {'category': spec.name, 'best_page_cap': spec.best_page_cap,
            'required_page_size': LEGACY_PAGE_SIZE, 'best_tail_known': tail_known,
            'missing_known_pages': [{'sort': k.sort, 'page': k.page} for k in missing],
            'ready_for_validation': tail_known and not missing}


@dataclass(frozen=True)
class CollectionPreview:
    rows: tuple[tuple[str, str, str], ...]
    requested_pages: tuple[PageKey, ...]
    raw_rows: int
    new_best_overlap: int


def collect_category(spec, provider):
    """All-or-nothing in-memory preview of the legacy NEW -> BEST plan."""
    require(spec.best_page_cap >= 1, 'Invalid BEST page cap')
    requested = []

    def fetch(sort, n):
        key = required_key(spec, sort, n)
        requested.append(key)
        return checked_page(provider, key)

    new = fetch('NEW', 1)
    best = fetch('BEST', 1)
    pages = [best]
    for n in range(2, min(spec.best_page_cap, best.total_pages) + 1):
        page = fetch('BEST', n)
        require((page.total_count, page.total_pages) == (best.total_count, best.total_pages),
                'BEST pagination changed during collection')
        pages.append(page)
    # Cross-page duplicate BEST IDs can indicate page drift; fail closed.
    seen_best = set()
    for page in pages:
        ids = {p.code for p in page.products}
        require(not seen_best.intersection(ids), 'Duplicate representative across BEST pages')
        seen_best.update(ids)
    new_rows = preview_rows(new)
    best_rows = tuple(row for page in pages for row in preview_rows(page))
    result = {}
    for row in (*new_rows, *best_rows):
        result.setdefault(row[0], row)  # Historical NEW-first precedence.
    return CollectionPreview(tuple(result.values()), tuple(requested),
                             len(new_rows) + len(best_rows),
                             len({p.code for p in new.products} & seen_best))
