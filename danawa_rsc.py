"""Strict offline decoder for observed Danawa catalog Flight responses.

This is not a general React Flight client. It accepts only the observed
root-action reference and inline JSON result shape, and performs no I/O.
"""
from dataclasses import dataclass
import json
import re


class CatalogSchemaError(ValueError):
    """An unverified response must not be used for price history."""


def require(condition, message):
    if not condition:
        raise CatalogSchemaError(message)


def obj(value):
    require(isinstance(value, dict), 'Expected object')
    return value


def integer(value, minimum=0):
    require(type(value) is int and value >= minimum, 'Expected bounded integer')
    return value


def boolean(value):
    require(type(value) is bool, 'Expected boolean')
    return value


def text(value, repair=False, *, field='text', product_code=None):
    require(isinstance(value, str), 'Expected string')
    if repair:
        # The supplied browser exports contain UTF-8 bytes misread using a
        # mixture of Windows-1252 and Latin-1. Recover only if the entire
        # string can be decoded strictly and contains actual Hangul.
        try:
            raw = b''.join(
                ch.encode('latin-1') if ord(ch) <= 255 else ch.encode('cp1252')
                for ch in value
            )
            candidate = raw.decode('utf-8')
            if re.search('[가-힣]', candidate):
                value = candidate
        except UnicodeError:
            pass
    # Do not silently delete control characters or replace undecodable data.
    invalid = sorted({ord(ch) for ch in value if 0x80 <= ord(ch) <= 0x9f
                      or ch == '\ufffd' or 0xd800 <= ord(ch) <= 0xdfff})
    if invalid:
        points = ','.join(f'U+{cp:04X}' for cp in invalid[:8])
        code = product_code if type(product_code) is int else 'unknown'
        raise CatalogSchemaError(
            f'Unresolved character encoding: product={code}, field={field}, '
            f'codepoints={points}')
    return value


@dataclass(frozen=True)
class CatalogPrice:
    minimum: int
    delivery_total: int
    unit_number: int
    unit_label: str
    status: int
    status_name: str


@dataclass(frozen=True)
class CatalogVariant:
    code: int
    label: str
    price: CatalogPrice
    visible: bool
    rank: int


@dataclass(frozen=True)
class CatalogProduct:
    code: int
    name: str
    own_label: str
    price: CatalogPrice
    variants: tuple[CatalogVariant, ...]


@dataclass(frozen=True)
class CatalogPage:
    page: int
    page_size: int
    total_count: int
    total_pages: int
    products: tuple[CatalogProduct, ...]


def decode_action(source):
    require(isinstance(source, str) and len(source) <= 32 * 1024 * 1024,
            'Invalid response length')
    records = {}
    for line in source.split('\n'):
        if not line.strip():
            continue
        key, sep, value = line.partition(':')
        require(sep and re.fullmatch('[0-9a-f]+', key) is not None and key not in records,
                'Unsupported or duplicate Flight record')
        try:
            records[key] = json.loads(value)
        except ValueError as exc:
            raise CatalogSchemaError('Unsupported non-JSON Flight record') from exc
    root = obj(records.get('0'))
    ref = root.get('a')
    require(isinstance(ref, str) and re.fullmatch(r'\$@[0-9a-f]+', ref) is not None,
            'Missing root action reference')
    # Unknown extra records may carry unresolved React objects. Fail closed.
    require(set(records) == {'0', ref[2:]}, 'Unsupported extra Flight records')
    result = obj(records.get(ref[2:]))
    require(result.get('success') is True, 'Action not successful')
    return obj(result.get('data'))


def parse_price(node, repair):
    code = node.get('productCode')
    price = obj(node.get('price'))
    unit = obj(node.get('priceUnit'))
    minimum = integer(price.get('min'))
    total = integer(price.get('total'))
    status = integer(node.get('productStatus'))
    status_name = text(node.get('productStatusName'), repair,
                       field='productStatusName', product_code=code)
    unit_number = integer(unit.get('number'))
    unit_label = text(unit.get('unitText'), repair,
                      field='priceUnit.unitText', product_code=code)
    require(not unit_number or bool(unit_label), 'Unit price lacks unit')
    return CatalogPrice(minimum, total, unit_number, unit_label, status, status_name)


def parse_product(node, repair):
    node = obj(node)
    code = integer(node.get('productCode'), 1)
    name = text(obj(node.get('name')).get('full'), repair,
                field='name.full', product_code=code)
    require(bool(name.strip()), 'Missing product name')
    children = node.get('bundleProductList')
    require(isinstance(children, list), 'Missing variant list')
    variants = []
    for child in children:
        child = obj(child)
        variants.append(CatalogVariant(
            integer(child.get('productCode'), 1),
            text(child.get('bundleName'), repair, field='bundleName',
                 product_code=child.get('productCode')),
            parse_price(child, repair),
            boolean(child.get('isDefaultShow')),
            integer(child.get('popularRank')),
        ))
    ids = {v.code for v in variants}
    require(len(ids) == len(variants), 'Duplicate variant ID')
    require(not variants or code in ids, 'Representative variant not present')
    return CatalogProduct(code, name, text(node.get('productBundleName'), repair,
                                           field='productBundleName', product_code=code),
                          parse_price(node, repair), tuple(variants))


def parse_catalog(source, *, repair_mojibake=False, expected_page=None, expected_size=None):
    data = decode_action(source)
    p = obj(data.get('pagination'))
    page = integer(p.get('currentPage'), 1)
    size = integer(p.get('listCount'), 1)
    count = integer(p.get('totalCount'))
    pages = integer(p.get('totalPages'))
    require(count == integer(data.get('totalCount')), 'Conflicting total count')
    require(pages == (count + size - 1) // size, 'Conflicting total pages')
    require(page <= max(1, pages), 'Page out of range')
    require(boolean(p.get('hasNextPage')) == (page < pages), 'Invalid next page')
    require(boolean(p.get('hasPrevPage')) == (page > 1), 'Invalid previous page')
    require(expected_page is None or page == expected_page, 'Unexpected page')
    require(expected_size is None or size == expected_size, 'Unexpected page size')
    raw = data.get('products')
    require(isinstance(raw, list), 'Missing products')
    require(len(raw) == min(size, max(0, count - (page - 1) * size)),
            'Incomplete product page')
    products = tuple(parse_product(node, repair_mojibake) for node in raw)
    require(len({p.code for p in products}) == len(products), 'Duplicate representative ID')
    return CatalogPage(page, size, count, pages, products)
