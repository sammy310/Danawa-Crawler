"""Read-only inspection of a saved public category HTML document.

Distinguishes visible markup candidates from standard JSON-LD and framework
markers. Does not execute scripts, call the network, replay internal requests,
or infer permission or a working collection contract from the result.
"""
import argparse
import base64
import json
import re
import sys
from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup

from danawa_catalog_collection import category_id
from danawa_rsc import CatalogSchemaError, require
from danawa_rsc_preview import load_capture

MAX_DOCUMENT = 32 * 1024 * 1024


def product_id(url, page_url):
    if not isinstance(url, str) or not url:
        return None
    parts = urlsplit(urljoin(page_url, url))
    if (parts.scheme, parts.netloc, parts.path) != ('https', 'prod.danawa.com', '/info/'):
        return None
    values = parse_qs(parts.query).get('pcode', [])
    return values[0] if len(values) == 1 and re.fullmatch('[0-9]+', values[0]) else None


def json_nodes(value):
    # Traverse only decoded data, never evaluate JavaScript.
    todo = [value]
    while todo:
        node = todo.pop()
        if isinstance(node, dict):
            yield node
            todo.extend(node.values())
        elif isinstance(node, list):
            todo.extend(node)


def inspect_document(html, page_url):
    category_id(page_url)
    require(isinstance(html, str) and len(html) <= MAX_DOCUMENT, 'Invalid document length')
    soup = BeautifulSoup(html, 'html.parser')
    title = soup.title.get_text(strip=True) if soup.title else ''
    scripts = soup.find_all('script')
    next_markers = any(
        '/_next/' in (s.get('src') or '') or s.get('id') == '__NEXT_DATA__'
        or 'self.__next_f.push' in (s.string or '') for s in scripts
    )
    ld_products = ld_offers = ld_items = invalid_ld = 0
    ld_ids = set()
    for script in scripts:
        if (script.get('type') or '').lower() != 'application/ld+json':
            continue
        try:
            value = json.loads(script.string or script.get_text())
        except (ValueError, TypeError):
            invalid_ld += 1
            continue
        for node in json_nodes(value):
            types = node.get('@type', [])
            types = [types] if isinstance(types, str) else types
            if not isinstance(types, list):
                continue
            types = {t.rsplit('/', 1)[-1] for t in types if isinstance(t, str)}
            if 'Product' in types:
                ld_products += 1
                pid = product_id(node.get('url'), page_url)
                if pid:
                    ld_ids.add(pid)
                if node.get('offers'):
                    ld_offers += 1
            if 'ListItem' in types:
                ld_items += 1
    # Exclude inert HTML containers from the visible-markup candidate count.
    for tag in soup.find_all(['script', 'style', 'template', 'noscript', 'head']):
        tag.decompose()
    anchors = {}
    for anchor in soup.find_all('a', href=True):
        if anchor.find_parent(attrs={'hidden': True}) or anchor.has_attr('hidden'):
            continue
        if anchor.get('aria-hidden') == 'true' or anchor.find_parent(attrs={'aria-hidden': 'true'}):
            continue
        pid = product_id(anchor['href'], page_url)
        if pid:
            anchors.setdefault(pid, set()).add(anchor.get_text(' ', strip=True))
    # Text is only a heuristic: amounts can be delivery charges or unrelated
    # prices. Never label them as validated per-product prices.
    currency_matches = len(re.findall(r'\d[\d,]*\s*원', soup.get_text(' ', strip=True)))
    legacy_nodes = len(soup.select('li[id^="productItem"]'))
    return {
        'category_id': category_id(page_url),
        'next_framework_markers': next_markers,
        'legacy_product_nodes': legacy_nodes,
        'markup_product_link_ids': len(anchors),
        'markup_product_ids_with_text': sum(any(labels) for labels in anchors.values()),
        'currency_text_matches': currency_matches,
        'jsonld_products': ld_products,
        'jsonld_products_with_offers': ld_offers,
        'jsonld_product_url_ids': len(ld_ids),
        'jsonld_list_items': ld_items,
        'invalid_jsonld_scripts': invalid_ld,
        'document_title_present': bool(title),
        'price_contract_verified': False,
        'automation_permission_verified': False,
    }


def document_entries(har, page_url):
    target = category_id(page_url)
    for i, entry in enumerate(har['log']['entries']):
        request = entry.get('request', {})
        if request.get('method') != 'GET':
            continue
        try:
            code = category_id(request.get('url', ''))
        except (ValueError, TypeError):
            continue
        if code != target:
            continue
        response = entry.get('response', {})
        content = response.get('content', {})
        if response.get('status') != 200 or content.get('mimeType', '').split(';')[0].strip().lower() != 'text/html':
            continue
        body = content.get('text')
        if not isinstance(body, str) or not body:
            continue
        if content.get('encoding') == 'base64':
            body = base64.b64decode(body, validate=True).decode('utf-8-sig')
        elif content.get('encoding') not in (None, ''):
            raise CatalogSchemaError('Unsupported document encoding')
        yield i, body


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('capture')
    cli.add_argument('--url', required=True, help='Public category URL matching the saved document')
    cli.add_argument('--html', action='store_true', help='Raw HTML saved from View Source')
    cli.add_argument('--entry', type=int, help='Choose document entry when multiple are present')
    args = cli.parse_args()
    try:
        raw = load_capture(args.capture)
        candidates = [(0, raw)] if args.html else list(document_entries(json.loads(raw), args.url))
        if args.entry is not None:
            candidates = [(i, body) for i, body in candidates if i == args.entry]
        if len(candidates) != 1:
            raise CatalogSchemaError(f'Expected one initial HTML document; found {len(candidates)}')
        index, body = candidates[0]
        result = inspect_document(body, args.url)
        result['entry_index'] = index
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(f'Document audit failed: {str(exc) if isinstance(exc, CatalogSchemaError) else type(exc).__name__}',
              file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
