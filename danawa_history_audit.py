"""Offline comparison of catalog pages with legacy price history.

No network, history edits, automatic identity merges or price backfilling.
"""
import argparse
import csv
from datetime import datetime
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from danawa_rsc import CatalogSchemaError, parse_catalog, require
from danawa_rsc_csv import preview_row
from danawa_rsc_preview import catalog_responses, load_capture


def read_history(handle):
    reader = csv.reader(handle, strict=True)
    header = next(reader, [])
    if len(header) < 3 or header[:2] != ['Id', 'Name']:
        raise CatalogSchemaError('Invalid history header')
    try:
        dates = [datetime.strptime(x, '%Y-%m-%d %H:%M:%S') for x in header[2:]]
    except ValueError as exc:
        raise CatalogSchemaError('Invalid history date') from exc
    if any(a >= b for a, b in zip(dates, dates[1:])):
        raise CatalogSchemaError('History dates not strictly increasing')
    result = {}
    for row in reader:
        if len(row) != len(header) or not re.fullmatch('[1-9][0-9]*', row[0]):
            raise CatalogSchemaError('Invalid history row')
        code = int(row[0])
        if code in result:
            raise CatalogSchemaError('Duplicate history ID')
        result[code] = (row[1], row[-1], next((v for v in reversed(row[2:])
                                               if v not in ('', '0')), None))
    return header[-1], result


def shape(value):
    """Compare order, rank-marker presence, label, unit, status and empty slots.

    Prices are intentionally excluded from structural parity comparisons.
    Unknown legacy cells are reported as unsupported, not silently normalized.
    """
    slots = []
    for slot in value.split('|'):
        if not slot:
            slots.append(('hidden',))
            continue
        rank = slot.startswith('_')
        parts = (slot[1:] if rank else slot).split('_')
        price = parts.pop()
        if re.fullmatch(r'[1-9]\d{0,2}(?:,\d{3})*', price):
            status = 'priced'
        elif price == '가격비교예정':
            status = price
        else:
            return None
        unit = ''
        if parts and re.fullmatch(r'[0-9,]+원/.+', parts[-1]):
            unit = parts.pop().split('원/', 1)[1]
        if len(parts) > 1:
            return None
        slots.append((rank, parts[0] if parts else '', unit, status))
    return tuple(slots)


def shape_changes(old, new):
    """Nonexclusive differences between parsed price shapes, not root causes.

    Per-label comparisons avoid treating reordered variants as rank changes.
    Status transitions refer to whole-cell availability, not variant identity.
    """
    old_visible = [slot for slot in old if slot != ('hidden',)]
    new_visible = [slot for slot in new if slot != ('hidden',)]
    old_labels = [slot[1] for slot in old_visible]
    new_labels = [slot[1] for slot in new_visible]
    changes = []
    if len(old) != len(new):
        changes.append('slot_count')
    if len(old_visible) != len(new_visible):
        changes.append('visible_option_count')
    if tuple(i for i, slot in enumerate(old) if slot == ('hidden',)) != tuple(
            i for i, slot in enumerate(new) if slot == ('hidden',)):
        changes.append('hidden_slots')
    if Counter(old_labels) != Counter(new_labels):
        changes.append('option_labels')
    elif old_labels != new_labels:
        changes.append('option_order')
    for index, label in ((0, 'rank_marker'), (2, 'unit'), (3, 'option_status')):
        # Compare only labels with the same multiplicity on both sides.
        for option in set(old_labels) & set(new_labels):
            a = [slot[index] for slot in old_visible if slot[1] == option]
            b = [slot[index] for slot in new_visible if slot[1] == option]
            if len(a) == len(b) and Counter(a) != Counter(b):
                changes.append(label)
                break
    if not changes and old != new:
        changes.append('combined_or_unclassified')
    return changes


def availability(slots):
    statuses = {slot[3] for slot in slots if slot != ('hidden',)}
    if statuses == {'priced'}:
        return 'priced'
    if statuses == {'가격비교예정'}:
        return 'pending'
    if statuses == {'priced', '가격비교예정'}:
        return 'mixed'
    return 'no_visible'


def audit_identity_groups(products, history):
    """Describe shared variant relationships without choosing canonical IDs.

    Group membership and prices are observations, not evidence of durable
    product equivalence. All representative rows remain independent.
    """
    products = {p.code: p for p in products}
    members = {code: {code, *(v.code for v in p.variants)}
               for code, p in products.items()}
    parents = defaultdict(set)
    for code, ids in members.items():
        for member in ids:
            parents[member].add(code)
    shared = {code: owners for code, owners in parents.items() if len(owners) > 1}
    remaining = {owner for owners in shared.values() for owner in owners}
    groups = []
    while remaining:
        component = set()
        pending = [min(remaining)]
        while pending:
            code = pending.pop()
            if code in component:
                continue
            component.add(code)
            for member in members[code]:
                pending.extend(parents[member] - component)
        remaining.difference_update(component)
        ids = sorted(component)
        all_members = set().union(*(members[code] for code in ids))
        shared_ids = sorted(code for code in all_members if code in shared)
        # Compare observations of each repeated child in its parent context.
        differences = {}
        for member in shared_ids:
            variants = [v for code in ids for v in products[code].variants
                        if v.code == member]
            fields = [field for field in ('label', 'price', 'visible', 'rank')
                      if len({getattr(v, field) for v in variants}) > 1]
            if fields:
                differences[str(member)] = fields
        existing = sorted(all_members & history.keys())
        observed = [code for code in existing if history[code][1] not in ('', '0')]
        equal_latest = defaultdict(list)
        for code in observed:
            equal_latest[(history[code][0], history[code][1])].append(code)
        groups.append({
            'representatives': [{'id': code, 'name': products[code].name,
                                 'member_ids': sorted(members[code]),
                                 'in_history': code in history} for code in ids],
            'same_member_set': all(members[code] == members[ids[0]] for code in ids),
            'same_current_name': len({products[code].name for code in ids}) == 1,
            'same_current_csv_value': len({preview_row(products[code])[2] for code in ids}) == 1,
            'shared_ids': shared_ids,
            'shared_child_field_differences': differences,
            'historical_member_ids': existing,
            'historical_latest_observed_ids': observed,
            'identical_historical_name_and_latest_value_sets':
                sorted(sorted(codes) for codes in equal_latest.values() if len(codes) > 1),
        })
    candidates = []
    for code, p in sorted(products.items()):
        if code in history:
            continue
        historical = sorted((members[code] - {code}) & history.keys())
        if historical:
            candidates.append({'id': code, 'name': p.name, 'historical_variant_ids': historical,
                               'also_current_representatives': sorted(set(historical) & products.keys())})
    return {'shared_member_count': len(shared), 'connected_group_count': len(groups),
            'affected_representative_count': sum(len(g['representatives']) for g in groups),
            'groups': groups, 'missing_representative_candidates': candidates,
            'automatic_merges': 0}


def compare_history(page, history):
    return compare_products(page.products, history)


def compare_products(products, history):
    counts = Counter()
    change_counts = Counter()
    availability_counts = Counter()
    examples = defaultdict(list)
    details = []
    by_variant = defaultdict(set)
    for product in products:
        for code in {product.code, *(v.code for v in product.variants)}:
            by_variant[code].add(product.code)
    collisions = sorted(code for code, parents in by_variant.items() if len(parents) > 1)
    for product in products:
        _, name, value = preview_row(product)
        counts['products'] += 1
        record = history.get(product.code)
        candidates = sorted(v.code for v in product.variants
                            if v.code != product.code and v.code in history)
        if record is None:
            counts['missing_id'] += 1
            if candidates:
                counts['missing_id_with_variant_candidates'] += 1
            details.append({'id': product.code, 'kind': 'missing_id',
                            'historical_variant_ids': candidates})
            continue
        counts['matched_id'] += 1
        old_name, latest, previous = record
        if old_name != name:
            counts['name_changed'] += 1
            details.append({'id': product.code, 'kind': 'name_changed'})
        if latest in ('', '0'):
            counts['no_latest_observation'] += 1
            details.append({'id': product.code, 'kind': 'no_latest_observation',
                            'has_prior_observation': previous is not None,
                            'historical_variant_ids': candidates})
            continue
        counts['latest_observation'] += 1
        old_shape, new_shape = shape(latest), shape(value)
        if old_shape is None or new_shape is None:
            kind = 'unsupported_shape'
        elif old_shape == new_shape:
            kind = 'same_shape'
        else:
            kind = 'different_shape'
        counts[kind] += 1
        if kind != 'same_shape':
            detail = {'id': product.code, 'kind': kind}
            if kind == 'different_shape':
                changes = shape_changes(old_shape, new_shape)
                transition = availability(old_shape) + '_to_' + availability(new_shape)
                change_counts.update(changes)
                availability_counts[transition] += 1
                detail.update({'changes': changes, 'availability_transition': transition})
                # Bounded examples per dimension; no raw prices, URLs, or history cells.
                sample = {'id': product.code, 'old_shape': old_shape, 'new_shape': new_shape,
                          'availability_transition': transition}
                for change in changes:
                    if len(examples[change]) < 3:
                        examples[change].append(sample)
                bucket = 'availability:' + transition
                if len(examples[bucket]) < 3:
                    examples[bucket].append(sample)
            details.append(detail)
    return {'counts': dict(counts), 'cross_group_variant_collisions': collisions,
            'shape_change_counts': dict(sorted(change_counts.items())),
            'shape_availability_transitions': dict(sorted(availability_counts.items())),
            'shape_examples': dict(sorted(examples.items())),
            'shape_changes_nonexclusive': True,
            'details': details, 'automatic_merges': 0}


def compare_collection_history(preview, observations, history, *, detail_limit=25):
    """Compare exactly the merged NEW-first collection, not the warmup."""
    require(tuple(obs.key for obs in observations) == preview.requested_pages,
            'History audit observations do not match collection plan')
    selected = {}
    for obs in observations:
        for product in obs.page.products:
            selected.setdefault(product.code, product)
    products = tuple(selected.values())
    require(tuple(preview_row(p) for p in products) == preview.rows,
            'History audit rows differ from merged collection')
    report = compare_products(products, history)
    report['identity_audit'] = audit_identity_groups(products, history)
    latest_ids = {code for code, (_, latest, _) in history.items()
                  if latest not in ('', '0')}
    report['historical_ids'] = len(history)
    report['historical_latest_observed_ids'] = len(latest_ids)
    report['historical_latest_ids_not_collected'] = len(latest_ids - set(selected))
    source_by_id = {}
    for obs in observations:
        for product in obs.page.products:
            source_by_id.setdefault(product.code, obs.key.sort)
    source_differences = Counter(source_by_id[d['id']] for d in report['details']
                                 if d['kind'] == 'different_shape')
    report['details_total'] = len(report['details'])
    report['details'] = report['details'][:detail_limit]
    report['details_truncated'] = report['details_total'] > len(report['details'])
    report['comparison_scope'] = 'merged_collection_only'
    report['shape_differences_by_source'] = dict(sorted(source_differences.items()))
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('capture')
    cli.add_argument('history', help='Read-only historical CSV (same category)')
    cli.add_argument('--entry', type=int)
    cli.add_argument('--repair-mojibake', action='store_true')
    args = cli.parse_args()
    try:
        candidates = list(catalog_responses(json.loads(load_capture(args.capture))))
        if args.entry is not None:
            candidates = [(i, body) for i, body in candidates if i == args.entry]
        if len(candidates) != 1:
            raise CatalogSchemaError('Expected one catalog response')
        page = parse_catalog(candidates[0][1], repair_mojibake=args.repair_mojibake)
        with Path(args.history).open(encoding='utf-8-sig', newline='') as handle:
            date, history = read_history(handle)
        result = compare_history(page, history)
        result['history_latest_date'] = date
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, csv.Error) as exc:
        print(f'Audit failed: {str(exc) if isinstance(exc, CatalogSchemaError) else type(exc).__name__}',
              file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
