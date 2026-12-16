"""Strict, offline legacy history append and verification.

Never modifies a source file. No backfill, renaming, identity merges or deletion.
The caller controls staging and any eventual publication.
"""
import csv
from datetime import datetime
from io import StringIO
import re

from danawa_rsc import require
from danawa_history_audit import read_history, shape

DATE_FORMAT = '%Y-%m-%d %H:%M:%S'


def parse_history(source):
    # Reuse the established strict historical validation before retaining cells.
    read_history(StringIO(source, newline=''))
    return list(csv.reader(StringIO(source, newline=''), strict=True))


def parse_date(value):
    try:
        parsed = datetime.strptime(value, DATE_FORMAT)
    except (TypeError, ValueError):
        require(False, 'Invalid observation timestamp')
    require(parsed.strftime(DATE_FORMAT) == value, 'Noncanonical observation timestamp')
    return parsed


def merge_history(source, observed_rows, timestamp):
    """Return new CSV text and aggregate counts, without writing anything.

    Existing names and all historic cells stay unchanged. Missing observations
    use the legacy 0 sentinel, not a newly invented price. New IDs get zeroes
    for prior dates. The collection provider has already resolved NEW-first
    precedence, so duplicate IDs at this boundary are a contract violation.
    """
    original = parse_history(source)
    header, old_rows = original[0], original[1:]
    now = parse_date(timestamp)
    require(now > parse_date(header[-1]), 'Observation timestamp is not newer')
    observed = validated_observations(observed_rows)
    old = {row[0]: row for row in old_rows}
    result = [row + [observed[row[0]][1] if row[0] in observed else '0']
              for row in old_rows]
    result.extend([code, name, *(['0'] * (len(header) - 2)), price]
                  for code, (name, price) in observed.items() if code not in old)
    result.sort(key=lambda row: row[1])
    output = StringIO(newline='')
    csv.writer(output).writerows([header + [timestamp], *result])
    merged = output.getvalue()
    verify_history_append(source, merged, observed, timestamp)
    return merged, {'historical_rows': len(old), 'observed_rows': len(observed),
                    'existing_observed': len(old.keys() & observed.keys()),
                    'new_ids': len(observed.keys() - old.keys()),
                    'unobserved_old_ids': len(old.keys() - observed.keys()),
                    'result_rows': len(result), 'history_columns_added': 1}


def validated_observations(observed_rows):
    observed = {}
    for row in observed_rows:
        require(len(row) == 3 and all(isinstance(x, str) for x in row),
                'Invalid observation row')
        code, name, price = row
        require(re.fullmatch('[1-9][0-9]*', code) is not None and bool(name.strip())
                and '\x00' not in name, 'Invalid observation identity')
        parsed = shape(price)
        require(parsed is not None and any(slot != ('hidden',) for slot in parsed),
                'Invalid observation price structure')
        require(code not in observed, 'Duplicate observation ID')
        observed[code] = (name, price)
    require(bool(observed), 'Empty observation')
    return observed


def verify_history_append(source, result, observed, timestamp):
    before, after = parse_history(source), parse_history(result)
    require(after[0] == before[0] + [timestamp], 'History header changed')
    old = {row[0]: row for row in before[1:]}
    new = {row[0]: row for row in after[1:]}
    require(new.keys() == old.keys() | observed.keys(), 'History identity set changed')
    for code, row in old.items():
        require(new[code][:-1] == row, 'Historical cell or name changed')
        require(new[code][-1] == (observed[code][1] if code in observed else '0'),
                'Incorrect appended observation')
    for code in observed.keys() - old.keys():
        name, price = observed[code]
        require(new[code] == [code, name, *(['0'] * (len(before[0]) - 2)), price],
                'Incorrect new history row')


def history_period(source, timestamp):
    """Preflight the active CSV; do not silently split mixed-month files."""
    original = parse_history(source)
    dates = [parse_date(value) for value in original[0][2:]]
    now = parse_date(timestamp)
    require(now > dates[-1], 'Observation timestamp is not newer')
    months = {date.strftime('%Y-%m') for date in dates}
    require(len(months) == 1, 'Active history contains multiple months')
    previous_month = months.pop()
    current_month = now.strftime('%Y-%m')
    return previous_month if previous_month != current_month else None


def prepare_monthly_update(source, observed_rows, timestamp):
    """Plan one category update; prior-month source must be archived verbatim."""
    archive_month = history_period(source, timestamp)
    observed = validated_observations(observed_rows)
    if archive_month is None:
        active, counts = merge_history(source, observed_rows, timestamp)
        return active, archive_month, counts
    old = parse_history(source)
    output = StringIO(newline='')
    rows = [[code, name, price] for code, (name, price) in observed.items()]
    rows.sort(key=lambda row: row[1])
    csv.writer(output).writerows([['Id', 'Name', timestamp], *rows])
    active = output.getvalue()
    verify_monthly_update(source, active, observed, timestamp, archive_month)
    historical_ids = {row[0] for row in old[1:]}
    return active, archive_month, {
        'historical_rows': len(historical_ids), 'observed_rows': len(observed),
        'existing_observed': len(historical_ids & observed.keys()),
        'new_ids': len(observed.keys() - historical_ids),
        'unobserved_old_ids': len(historical_ids - observed.keys()),
        'result_rows': len(rows), 'history_columns_added': 1,
    }


def verify_monthly_update(source, active, observed, timestamp, archive_month):
    require(history_period(source, timestamp) == archive_month,
            'History month plan changed')
    if archive_month is None:
        verify_history_append(source, active, observed, timestamp)
        return
    rows = parse_history(active)
    require(rows[0] == ['Id', 'Name', timestamp], 'New month header mismatch')
    require({row[0]: tuple(row[1:]) for row in rows[1:]} == observed,
            'New month observations changed')
