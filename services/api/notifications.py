"""Deadline emails for tenders a user has saved or is bidding on.

A user opts in (default off) and only gets mail once their address is confirmed, so nobody can be mailed by someone
else signing up with their address. Each tender is mentioned once per closing date. Run daily:

    python -m services.api.notifications send [--days N]

Only open tender notices count: corrigenda, cancellations and award notices are not deadlines.
"""
import argparse
import json
import sys
from datetime import date, timedelta

from . import accounts
from .catalog import connect, initialize, today

DEFAULT_DAYS = 3
MAX_DAYS = 14


def initialize_notifications(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS notify_prefs (user_id INTEGER PRIMARY KEY REFERENCES users(id),
                                                 email_deadlines INTEGER NOT NULL DEFAULT 0, days INTEGER NOT NULL DEFAULT 3);
        CREATE TABLE IF NOT EXISTS notify_sent (user_id INTEGER NOT NULL, tender_id TEXT NOT NULL, closes TEXT NOT NULL,
                                                sent_on TEXT NOT NULL, PRIMARY KEY(user_id, tender_id, closes));
    """)


def preferences(db, user_id):
    row = db.execute('SELECT email_deadlines,days FROM notify_prefs WHERE user_id=?', (user_id,)).fetchone()
    return {'email_deadlines': bool(row[0]) if row else False, 'days': row[1] if row else DEFAULT_DAYS,
            'verified': accounts.is_verified(db, user_id)}


def set_preferences(db, user_id, email_deadlines, days):
    days = max(1, min(MAX_DAYS, int(days)))
    db.execute('INSERT INTO notify_prefs VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET email_deadlines=excluded.email_deadlines, days=excluded.days',
               (user_id, int(bool(email_deadlines)), days))
    return preferences(db, user_id)


def due(db, user_id, days, current):
    last = current + timedelta(days=days)
    rows = db.execute('SELECT t.data FROM tenders t WHERE t.id IN (SELECT tender_id FROM saved WHERE user_id=? '
                      'UNION SELECT tender_id FROM bids WHERE user_id=?)', (user_id, user_id)).fetchall()
    found = []
    for (data,) in rows:
        row = json.loads(data)
        if row.get('notice_type', 'Tender notice') != 'Tender notice':
            continue
        if current <= date.fromisoformat(row['closes']) <= last:
            found.append(row)
    return sorted(found, key=lambda r: (r['closes'], r['id']))


def digest_text(rows, current, base):
    lines = ['These tenders you follow close soon on TenderGuru:', '']
    for row in rows:
        left = (date.fromisoformat(row['closes']) - current).days
        when = 'today' if left == 0 else 'tomorrow' if left == 1 else f'in {left} days'
        lines.append(f"- {row['title']} ({row['district']}), closes {row['closes']}, {when}")
        lines.append(f"  {base}/tenders/{row['id']}")
    lines += ['', 'Listing dates can differ from the real bid deadline: check the official notice before relying on them.',
              'Turn these emails off any time from the Deadlines page.']
    return '\n'.join(lines)


def run(current=None, base='', days=None):
    current = current or today()
    summary = {'users': 0, 'emails': 0, 'tenders': 0, 'skipped_unverified': 0, 'failed': 0}
    with connect() as db:
        users = db.execute('SELECT u.id,u.email,p.days FROM users u JOIN notify_prefs p ON p.user_id=u.id '
                           'WHERE p.email_deadlines=1').fetchall()
        for user_id, email, own_days in users:
            if not accounts.is_verified(db, user_id):
                summary['skipped_unverified'] += 1
                continue
            rows = [r for r in due(db, user_id, days or own_days, current)
                    if not db.execute('SELECT 1 FROM notify_sent WHERE user_id=? AND tender_id=? AND closes=?',
                                      (user_id, r['id'], r['closes'])).fetchone()]
            if not rows:
                continue
            summary['users'] += 1
            subject = f"{len(rows)} tender deadline{'s' if len(rows) != 1 else ''} coming up"
            if not accounts.send(email, subject, digest_text(rows, current, base)):
                summary['failed'] += 1
                continue
            db.executemany('INSERT OR IGNORE INTO notify_sent VALUES (?,?,?,?)',
                           [(user_id, r['id'], r['closes'], current.isoformat()) for r in rows])
            db.commit()
            summary['emails'] += 1
            summary['tenders'] += len(rows)
    return summary


def main(argv=None):
    import os
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=['send'])
    parser.add_argument('--days', type=int)
    options = parser.parse_args(argv)
    if not accounts.configured():
        print('Outgoing mail is not set up (TENDERGURU_SMTP_HOST); nothing was sent.', file=sys.stderr)
        return 1
    initialize()
    print(run(base=os.environ.get('TENDERGURU_ORIGIN', '').rstrip('/'), days=options.days))
    return 0


if __name__ == '__main__':
    sys.exit(main())
