import json
import os
import sqlite3
from . import database
from contextlib import nullcontext
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'https://bankura.gov.in/notice_category/tenders/'
DISTRICTS = sorted(('Alipurduar;Bankura;Birbhum;Cooch Behar;Dakshin Dinajpur;Darjeeling;Hooghly;Howrah;Jalpaiguri;Jhargram;Kalimpong;Kolkata;Malda;Murshidabad;Nadia;North 24 Parganas;Paschim Bardhaman;Paschim Medinipur;Purba Bardhaman;Purba Medinipur;Purulia;South 24 Parganas;Uttar Dinajpur').split(';'))
DEPARTMENTS = json.loads((ROOT / 'data/departments.json').read_text(encoding='utf-8'))

def today():
    return datetime.now(ZoneInfo('Asia/Kolkata')).date()


_decorated = {'key': None, 'rows': None}
SETTLE_SECONDS = 0.05


def decorated_rows():
    """Every tender, decorated, shared between requests. Decorating thousands of rows on every search was the main cost
    under load, so the result is kept until the database file changes (any commit rewrites it, whoever made it) or the
    date or minute changes (portal deadlines can include a time). Callers must treat the rows as read-only.

    A file's modified time has a coarse tick, so a result built within SETTLE_SECONDS of the last change is used once
    and not kept: a second change inside the same tick could otherwise go unnoticed."""
    path = os.environ.get('TENDERGURU_DB', str(ROOT / 'tenderguru.sqlite3'))
    try:
        if database.postgres_enabled():
            raise OSError('File cache disabled for shared PostgreSQL catalogue')
        info = os.stat(path)
        key = (path, info.st_mtime_ns, info.st_size, info.st_ino, today(), int(datetime.now().timestamp() // 60))
    except OSError:
        key = None
    if key is not None and _decorated['key'] == key:
        return _decorated['rows']
    with connect() as db:
        try:
            records = db.execute('SELECT data FROM tenders WHERE id NOT IN (SELECT tender_id FROM hidden_tenders)').fetchall()
        except sqlite3.OperationalError:  # operator tools not set up yet
            records = db.execute('SELECT data FROM tenders').fetchall()
        rows = [decorate(json.loads(data)) for (data,) in records]
    settled = key is not None and (datetime.now().timestamp() - key[1] / 1e9) > SETTLE_SECONDS
    _decorated['key'], _decorated['rows'] = (key, rows) if settled else (None, None)
    return rows

from .budget import budget  # noqa: E402,F401  (kept importable from catalog)
from .registry import category_by_slug

def snapshot():
    raw = json.loads((ROOT / 'data/bankura.json').read_text(encoding='utf-8'))
    base = 'https://cdn.s3waas.gov.in/s38e82ab7243b7c66d768f1b8ce1c967eb/uploads/2026/12/'
    return [dict(id=doc, authority=authority, reference=reference, opens=start, closes=end,
                 department=department, district='Bankura', document=base + doc + '.pdf',
                 source=SOURCE, checked='2026-12-09', title='Tender notice from ' + authority)
            for doc, authority, reference, start, end, department in raw]

def connect():
    return database.connect(os.environ.get('TENDERGURU_DB', str(ROOT / 'tenderguru.sqlite3')))

def initialize(*, db=None, seed=True):
    from .awards import initialize_awards
    with (nullcontext(db) if db is not None else connect()) as db:
        if database.postgres_enabled():
            db.execute('BEGIN IMMEDIATE')  # Serialize schema creation and seed updates across processes.
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, password TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS source_runs (id INTEGER PRIMARY KEY, district TEXT NOT NULL, checked_at TEXT NOT NULL, records INTEGER NOT NULL, error TEXT);
        CREATE TABLE IF NOT EXISTS tenders (id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS admins (user_id INTEGER PRIMARY KEY REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS import_log (id INTEGER PRIMARY KEY, kind TEXT, imported_at TEXT, records INTEGER, user_id INTEGER REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS ai_usage (user_id INTEGER REFERENCES users(id), day TEXT, calls INTEGER, PRIMARY KEY(user_id, day));
        CREATE TABLE IF NOT EXISTS sessions (digest TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS company_profiles (user_id INTEGER PRIMARY KEY REFERENCES users(id), name TEXT NOT NULL, district TEXT NOT NULL, trades TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS bids (user_id INTEGER REFERENCES users(id), tender_id TEXT REFERENCES tenders(id), stage TEXT NOT NULL, PRIMARY KEY(user_id,tender_id));
        CREATE TABLE IF NOT EXISTS saved (user_id INTEGER REFERENCES users(id), tender_id TEXT REFERENCES tenders(id), PRIMARY KEY(user_id,tender_id));
        """)
        if seed:
            db.executemany('INSERT OR IGNORE INTO tenders VALUES (?,?)',
                           [(row['id'], json.dumps(row)) for row in snapshot()])
        initialize_awards(db, seed=seed)
        from .contractors import initialize_contractors
        from .pipeline import initialize_pipeline
        initialize_pipeline(db)
        initialize_contractors(db)
        from .ai import initialize_ai
        initialize_ai(db)
        from .accounts import initialize as initialize_accounts
        initialize_accounts(db)
        from . import manage, teams, vault
        for module in (manage, teams, vault):
            module.initialize(db)
        from .notifications import initialize_notifications
        initialize_notifications(db)
        from .source_fetch import initialize as initialize_collection
        initialize_collection(db)
        from . import engine, documents
        engine.initialize(db)
        documents.initialize(db)
        from . import primary_portals
        primary_portals.initialize(db)
        manage.ensure_versions(db)
        from . import award_extract
        award_extract.initialize(db)

def decorate(row):
    current = today()
    row['status'] = ('Upcoming' if current < date.fromisoformat(row['opens']) else
                     'Closed' if current > date.fromisoformat(row['closes']) else 'Open')
    if row.get('closes_at'):
        try:
            deadline = datetime.fromisoformat(row['closes_at'])
            if deadline.tzinfo and datetime.now(ZoneInfo('Asia/Kolkata')) > deadline:
                row['status'] = 'Closed'
        except (ValueError, TypeError):
            pass  # Legacy rows without a supported timestamp retain date-based status.
    if row.get('notice_type') in {'Cancellation notice', 'Corrigendum', 'Award notice'}:
        row['status'] = row['notice_type']
    row['budget'] = budget(row.get('official'), row.get('emd'), row.get('emd_percentage'), row.get('emd_kind', 'unknown'))
    row['work_types'] = [found['name'] for found in (category_by_slug(slug) for slug in row.get('categories', [])) if found]
    return row
