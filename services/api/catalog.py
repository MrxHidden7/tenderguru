import json
import os
import sqlite3
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'https://bankura.gov.in/notice_category/tenders/'
DISTRICTS = sorted(('Alipurduar;Bankura;Birbhum;Cooch Behar;Dakshin Dinajpur;Darjeeling;Hooghly;Howrah;Jalpaiguri;Jhargram;Kalimpong;Kolkata;Malda;Murshidabad;Nadia;North 24 Parganas;Paschim Bardhaman;Paschim Medinipur;Purba Bardhaman;Purba Medinipur;Purulia;South 24 Parganas;Uttar Dinajpur').split(';'))
DEPARTMENTS = json.loads((ROOT / 'data/departments.json').read_text())

def today():
    return datetime.now(ZoneInfo('Asia/Kolkata')).date()

def budget(official=None, emd=None, percentage=None, kind='unknown'):
    numbers = [Decimal(str(value)) if value is not None else None for value in (official, emd, percentage)]
    if any(n is not None and (not n.is_finite() or n < 0) for n in numbers):
        raise ValueError('Financial values must be finite and non-negative.')
    official, emd, percentage = numbers
    if official:
        return {'label': 'Official Budget', 'amount': str(official)}
    if emd and kind in {'unknown', 'proportional'} and percentage != 0:
        rate = percentage if percentage is not None else Decimal(2)
        amount = (emd * 100 / rate).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
        return {'label': 'Estimated Budget', 'amount': str(amount), 'emd_percentage': str(rate)}
    return {'label': 'Budget Not Disclosed', 'amount': None}

def snapshot():
    raw = json.loads((ROOT / 'data/bankura.json').read_text())
    base = 'https://cdn.s3waas.gov.in/s38e82ab7243b7c66d768f1b8ce1c967eb/uploads/2026/12/'
    return [dict(id=doc, authority=authority, reference=reference, opens=start, closes=end,
                 department=department, district='Bankura', document=base + doc + '.pdf',
                 source=SOURCE, checked='2026-12-09', title='Tender notice from ' + authority)
            for doc, authority, reference, start, end, department in raw]

def connect():
    db = sqlite3.connect(os.environ.get('TENDERGURU_DB', str(ROOT / 'tenderguru.sqlite3')), timeout=10)
    db.execute('PRAGMA foreign_keys=ON')
    return db

def initialize():
    from .awards import initialize_awards
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS source_runs (id INTEGER PRIMARY KEY, district TEXT NOT NULL, checked_at TEXT NOT NULL, records INTEGER NOT NULL, error TEXT);
        CREATE TABLE IF NOT EXISTS tenders (id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS admins (user_id INTEGER PRIMARY KEY REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS import_log (id INTEGER PRIMARY KEY, kind TEXT, imported_at TEXT, records INTEGER, user_id INTEGER REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS ai_usage (user_id INTEGER REFERENCES users(id), day TEXT, calls INTEGER, PRIMARY KEY(user_id, day));
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, password TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions (digest TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS company_profiles (user_id INTEGER PRIMARY KEY REFERENCES users(id), name TEXT NOT NULL, district TEXT NOT NULL, trades TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS bids (user_id INTEGER REFERENCES users(id), tender_id TEXT REFERENCES tenders(id), stage TEXT NOT NULL, PRIMARY KEY(user_id,tender_id));
        CREATE TABLE IF NOT EXISTS saved (user_id INTEGER REFERENCES users(id), tender_id TEXT REFERENCES tenders(id), PRIMARY KEY(user_id,tender_id));
        """)
        db.executemany('INSERT OR IGNORE INTO tenders VALUES (?,?)',
                       [(row['id'], json.dumps(row)) for row in snapshot()])
        initialize_awards(db)

def decorate(row):
    current = today()
    row['status'] = ('Upcoming' if current < date.fromisoformat(row['opens']) else
                     'Closed' if current > date.fromisoformat(row['closes']) else 'Open')
    if row.get('notice_type') in {'Cancellation notice', 'Corrigendum'}:
        row['status'] = row['notice_type']
    row['budget'] = budget(row.get('official'), row.get('emd'), row.get('emd_percentage'), row.get('emd_kind', 'unknown'))
    return row
