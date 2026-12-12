"""Maintain one explicitly managed issue per continuous crawl incident."""

import re

MARKER = '<!-- danawa-crawler-managed-incident:v1 -->'
TITLE = 'Danawa crawler outage (active)'


def report_incident(repo, failed, skipped, reason, timestamp, run_key, run_url):
    active = [
        issue for issue in repo.get_issues(state='open')
        if issue.pull_request is None and issue.title == TITLE
        and (issue.body or '').startswith(MARKER)
        and issue.user.login == 'github-actions[bot]'
    ]
    issue = min(active, key=lambda item: item.number) if active else None
    if not failed:
        if issue:
            issue.create_comment(f'Recovered at {timestamp}. All categories succeeded. {run_url}')
            issue.edit(state='closed')
        return

    previous = issue.body or '' if issue else ''
    count_match = re.search(r'^Failed runs: (\d+)$', previous, re.M)
    key_match = re.search(r'^Last run key: ([\d:]+)$', previous, re.M)
    first_match = re.search(r'^First failure: (.+)$', previous, re.M)
    count = int(count_match.group(1)) if count_match else 0
    if not run_key or not key_match or key_match.group(1) != run_key:
        count += 1
    first = first_match.group(1) if first_match else timestamp
    skipped_set = set(skipped)
    attempted_failures = [name for name in failed if name not in skipped_set]
    body = '\n'.join([
        MARKER,
        f'First failure: {first}',
        f'Last failure: {timestamp}',
        f'Failed runs: {count}',
        f'Last run key: {run_key}',
        f'Latest Actions run: {run_url or "not available"}',
        '',
        f'Upstream stop: {reason or "none; inspect the run log"}',
        '',
        'Failed categories: ' + (', '.join(attempted_failures) or 'none'),
        'Not attempted: ' + (', '.join(skipped) or 'none'),
        '',
        'Failed/skipped categories are not merged into price history.',
    ])
    if issue:
        issue.edit(body=body)
    else:
        repo.create_issue(title=TITLE, body=body, labels=['bug'])
