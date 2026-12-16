"""Preview legacy-format rows from an offline CatalogPage.

No history merge or network access. Unknown status, ambiguous variant or
unsupported format blocks the preview rather than inventing a price.
"""
from danawa_rsc import CatalogSchemaError


def safe_label(value):
    if any(ch in value for ch in ('_', '|', '\r', '\n')):
        raise CatalogSchemaError('Unescaped legacy label separator')
    return value


def price_text(price):
    if price.status == 1 and price.minimum > 0:
        return f'{price.minimum:,}'
    if price.status == 3 and price.minimum == 0 and price.status_name == '가격비교예정':
        return price.status_name
    raise CatalogSchemaError('Unverified product status or missing price')


def format_variant(label, price, rank=0):
    label = safe_label(label)
    if rank not in (0, 1, 2):
        raise CatalogSchemaError('Unverified ranking format')
    parts = [label] if label else []
    if price.unit_number:
        if price.status != 1:
            raise CatalogSchemaError('Unexpected unit price on unavailable product')
        parts.append(f'{price.unit_number:,}원/{safe_label(price.unit_label)}')
    parts.append(price_text(price))
    # Legacy formatter stripped "1위"/"2위" but left its underscore.
    return ('_' if rank else '') + '_'.join(parts)


def preview_row(product):
    if product.variants:
        visible = [v for v in product.variants if v.visible]
        if not visible or product.code not in {v.code for v in visible}:
            raise CatalogSchemaError('Representative is not in visible variants')
        # Historical FormatProductPrice keeps interior/trailing empty slots.
        # Leading hidden entries are omitted until the first visible price.
        values = []
        for variant in product.variants:
            if variant.visible:
                values.append(format_variant(variant.label, variant.price, variant.rank))
            elif values:
                values.append('')
    else:
        values = [format_variant(product.own_label, product.price)]
    return str(product.code), product.name, '|'.join(values)


def preview_rows(page):
    # Construct and validate the entire page before emitting any preview.
    return tuple(preview_row(product) for product in page.products)
