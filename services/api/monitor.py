"""Health monitor: finds problems the site itself would never announce, and tells the operator once.

    python -m services.api.monitor check      # exit 0 healthy, 3 problems found (and reported), other = could not run

It looks for: a database that fails its integrity check or holds no tenders; a district sync that has stopped or is
failing everywhere; no recent local backup; a configured off-server copy that has stopped; a nearly full disk.

Alerts go to TENDERGURU_ALERT_WEBHOOK (a Slack- or Discord-style incoming webhook, sent as JSON with "text" and "content")
and/or TENDERGURU_ALERT_EMAIL (needs the SMTP settings). Neither set: problems are only printed. An alert is sent when the
set of problems changes, when everything recovers, and once a day while a problem persists, so a long outage is not a flood.
"""
import argparse
import json
import os
import shutil
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from . import accounts, backup, database
from .catalog import connect, initialize

SYNC_MAX_HOURS = 3         # alert after three hourly intervals
BACKUP_MAX_HOURS = 36      # the backup timer runs nightly
DISK_MIN_FREE = 0.10
REPEAT_SECONDS = 24 * 3600
EXIT_PROBLEMS = 3


def data_folder():
    return backup.database_path().parent


def hours_since(stamp, now):
    return (now - stamp) / 3600


def check(now=None):
    """Return a list of plain-language problems (empty when healthy)."""
    now = now or time.time()
    problems = []
    try:
        with connect() as db:
            if not database.postgres_enabled() and db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                problems.append('The database failed its integrity check. Restore from a backup.')
            if db.execute('SELECT COUNT(*) FROM tenders').fetchone()[0] == 0:
                problems.append('The database holds no tenders.')
            runs = db.execute('SELECT checked_at, error FROM source_runs ORDER BY id DESC LIMIT 60').fetchall()
    except Exception as error:  # an unreadable database is itself the problem to report
        return [f'The database could not be read: {type(error).__name__}.']
    if runs:
        newest = max(datetime.fromisoformat(stamp).timestamp() for stamp, _ in runs)
        if hours_since(newest, now) > SYNC_MAX_HOURS:
            problems.append(f'The tender sync has not run for {round(hours_since(newest, now))} hours.')
        else:
            recent = [error for stamp, error in runs if hours_since(datetime.fromisoformat(stamp).timestamp(), now) <= 24]
            if recent and all(recent):
                problems.append('Every district failed in the last 24 hours of syncing: ' + str(recent[0])[:120])
    else:
        problems.append('The tender sync has never run.')
    pattern = 'tenderguru-*.pgdump' if database.postgres_enabled() else 'tenderguru-*.sqlite3.gz'
    files = sorted(backup.backup_folder().glob(pattern), key=lambda path: path.stat().st_mtime) \
        if backup.backup_folder().exists() else []
    if not files:
        problems.append('There is no database backup yet.')
    elif hours_since(files[-1].stat().st_mtime, now) > BACKUP_MAX_HOURS:
        problems.append(f'The newest backup is {round(hours_since(files[-1].stat().st_mtime, now))} hours old.')
    if os.environ.get('TENDERGURU_BACKUP_BUCKET'):
        marker = data_folder() / 'offsite-last'
        try:
            last = float(marker.read_text().strip())
        except (OSError, ValueError):
            last = None
        if last is None:
            problems.append('An off-server backup is configured but has never completed.')
        elif hours_since(last, now) > BACKUP_MAX_HOURS:
            problems.append(f'The last off-server backup was {round(hours_since(last, now))} hours ago.')
    usage = shutil.disk_usage(data_folder())
    if usage.free / usage.total < DISK_MIN_FREE:
        problems.append(f'The disk is {100 - int(100 * usage.free / usage.total)}% full.')
    return problems


def notify(text):
    """Send an alert on every configured channel. Returns the list of channels that accepted it."""
    sent = []
    hook = os.environ.get('TENDERGURU_ALERT_WEBHOOK', '').strip()
    if hook.startswith('https://'):
        request = urllib.request.Request(hook, data=json.dumps({'text': text, 'content': text}).encode(),
                                         headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=15):
                sent.append('webhook')
        except OSError:
            pass
    to = os.environ.get('TENDERGURU_ALERT_EMAIL', '').strip()
    if to and accounts.send(to, 'TenderGuru alert', text):
        sent.append('email')
    return sent


def decide(problems, state, now):
    """Should an alert go out now? Returns (message or None, new state)."""
    previous = set(state.get('problems', []))
    current = set(problems)
    if current == previous and not (current and now - state.get('alerted', 0) >= REPEAT_SECONDS):
        return None, state
    if not current:
        return 'TenderGuru has recovered: all checks pass.', {'problems': [], 'alerted': now}
    lines = ['TenderGuru needs attention:'] + ['- ' + text for text in sorted(current)]
    return '\n'.join(lines), {'problems': sorted(current), 'alerted': now}


def run(now=None):
    now = now or time.time()
    problems = check(now)
    path = data_folder() / 'monitor-state.json'
    try:
        state = json.loads(path.read_text())
    except (OSError, ValueError):
        state = {}
    message, new_state = decide(problems, state, now)
    if message:
        channels = notify(message)
        print(message + (f'\n(alert sent by {", ".join(channels)})' if channels else '\n(no alert channel configured or reachable)'))
        if channels or not (os.environ.get('TENDERGURU_ALERT_WEBHOOK') or os.environ.get('TENDERGURU_ALERT_EMAIL')):
            path.write_text(json.dumps(new_state))  # an alert that failed to send is retried next run
    elif problems:
        print('Still failing (already alerted): ' + '; '.join(problems))
    else:
        print('All checks pass.')
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python -m services.api.monitor')
    parser.add_argument('command', choices=['check'])
    parser.parse_args(argv)
    initialize()
    return EXIT_PROBLEMS if run() else 0


if __name__ == '__main__':
    sys.exit(main())
