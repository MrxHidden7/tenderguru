"""Durable collection outbox, fenced job leases and source circuit breakers."""
import hashlib
import json
import time
import uuid

from . import catalog, registry

INTERVALS = {'sources': 3600, 'corrigenda': 1800, 'closed': 900, 'health': 900,
             'documents': 3600, 'awards': 21600, 'backup': 86400}
LEASE_SECONDS = 650


def initialize(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS engine_jobs (
        id TEXT PRIMARY KEY, kind TEXT NOT NULL, source_id TEXT NOT NULL,
        state TEXT NOT NULL, available REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
        token TEXT, lease_until REAL, published REAL, started REAL, finished REAL,
        detail TEXT NOT NULL DEFAULT '', created REAL NOT NULL);
    CREATE INDEX IF NOT EXISTS engine_due ON engine_jobs(state,available);
    CREATE TABLE IF NOT EXISTS engine_circuits (
        source_id TEXT PRIMARY KEY, failures INTEGER NOT NULL, next_allowed REAL NOT NULL,
        last_success REAL, detail TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS engine_verifications (
        source_id TEXT PRIMARY KEY, state TEXT NOT NULL, reason TEXT NOT NULL,
        requested REAL NOT NULL, reviewed_by INTEGER, reviewed REAL);
    CREATE TABLE IF NOT EXISTS engine_snapshots (
        kind TEXT PRIMARY KEY, data TEXT NOT NULL, checked REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS engine_connectors (
        source_id TEXT PRIMARY KEY, profile TEXT NOT NULL, updated_by INTEGER, updated REAL NOT NULL);
    ''')


def source(source_id):
    result = next((row for row in registry.SOURCES if row['id'] == source_id), None)
    if result is None:
        raise ValueError('Unknown source')
    return result


def enqueue(kind, source_id='', *, now=None, manual=False):
    if kind not in {'source', 'document', *INTERVALS}:
        raise ValueError('Unsupported job kind')
    if source_id and kind != 'document':
        source(source_id)
    now = time.time() if now is None else now
    interval = 1800 if kind == 'source' else 3600 if kind == 'document' else INTERVALS[kind]
    bucket = uuid.uuid4().hex if manual else str(int(now // interval))
    key = hashlib.sha256(f'{kind}:{source_id}:{bucket}'.encode()).hexdigest()
    with catalog.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        # A manual retry never creates a second active job for this source.
        existing = db.execute("SELECT id FROM engine_jobs WHERE kind=? AND source_id=? AND state IN ('queued','running') LIMIT 1",
                              (kind, source_id)).fetchone()
        if existing:
            return existing[0]
        db.execute('INSERT OR IGNORE INTO engine_jobs(id,kind,source_id,state,available,created) VALUES (?,?,?,?,?,?)',
                   (key, kind, source_id, 'queued', now, now))
    return key


def claim(job_id, now=None):
    now = time.time() if now is None else now
    token = uuid.uuid4().hex
    with catalog.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        updated = db.execute("UPDATE engine_jobs SET state='running',token=?,lease_until=?,started=?,finished=NULL,attempts=attempts+1 "
                             "WHERE id=? AND state='queued' AND available<=?", (token, now + LEASE_SECONDS, now, job_id, now))
        if not updated.rowcount:
            return None
        row = db.execute('SELECT kind,source_id,attempts FROM engine_jobs WHERE id=?', (job_id,)).fetchone()
    return {'id': job_id, 'kind': row[0], 'source_id': row[1], 'attempts': row[2], 'token': token}


def finish(job, state, detail='', now=None):
    now = time.time() if now is None else now
    retry = state == 'failed' and job['attempts'] < 5
    delay = min(21600, 60 * 2 ** min(job['attempts'], 8))
    with catalog.connect() as db:
        return db.execute('UPDATE engine_jobs SET state=?,detail=?,finished=?,available=?,published=NULL,lease_until=NULL '
                          "WHERE id=? AND token=? AND state='running'",
                          ('queued' if retry else state, detail[:1000], now, now + delay if retry else now,
                           job['id'], job['token'])).rowcount


def recover(now=None):
    now = time.time() if now is None else now
    with catalog.connect() as db:
        return db.execute("UPDATE engine_jobs SET state='queued',token=NULL,published=NULL,available=?,detail='Recovered expired worker lease' "
                          "WHERE state='running' AND lease_until<?", (now, now)).rowcount


def defer(job, delay=30, detail='Waiting for source host lease'):
    with catalog.connect() as db:
        db.execute("UPDATE engine_jobs SET state='queued',available=?,published=NULL,token=NULL,lease_until=NULL,"
                   "attempts=MAX(0,attempts-1),detail=? WHERE id=? AND token=? AND state='running'",
                   (time.time() + max(1, delay), detail[:1000], job['id'], job['token']))


def source_wait(source_id, now=None):
    """Return the normal polling delay, or None for a verification hold.

    Unvisited frontier pages may continue between hourly refreshes only after a
    successful batch. Error backoffs and verification holds always take priority.
    """
    now = time.time() if now is None else now
    with catalog.connect() as db:
        held = db.execute("SELECT 1 FROM engine_verifications WHERE source_id=? AND state='awaiting_review'", (source_id,)).fetchone()
        row = db.execute('SELECT failures,next_allowed FROM engine_circuits WHERE source_id=?', (source_id,)).fetchone()
        pending = db.execute('SELECT 1 FROM collection_frontier WHERE source_id=? AND checked_at IS NULL LIMIT 1', (source_id,)).fetchone()
        if source_id == 'gem-bidplus':
            pending = db.execute('SELECT 1 FROM portal_progress WHERE source_id=? AND next_page>1', (source_id,)).fetchone()
    if held:
        return None
    if row is None or (row[0] == 0 and pending and (source_id == 'gem-bidplus' or not source(source_id).get('collection_scope'))):
        return 0
    return max(0, row[1] - now)


def eligible(source_id, now=None):
    now = time.time() if now is None else now
    with catalog.connect() as db:
        row = db.execute('SELECT next_allowed FROM engine_circuits WHERE source_id=?', (source_id,)).fetchone()
        held = db.execute("SELECT 1 FROM engine_verifications WHERE source_id=? AND state='awaiting_review'", (source_id,)).fetchone()
    return not held and (row is None or row[0] <= now)


def record_source(source_id, result, now=None):
    now = time.time() if now is None else now
    state = result.get('state', 'fetch_error')
    good = state in {'collecting', 'collected', 'partial', 'extraction_required', 'connector_required'} and result.get('pages', 0) > 0
    detail = result.get('detail', '')[:1000]
    interval = max(60, int(source(source_id).get('polling_minutes', 60)) * 60)
    with catalog.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        old = db.execute('SELECT failures,last_success FROM engine_circuits WHERE source_id=?', (source_id,)).fetchone()
        failures = 0 if good else (old[0] if old else 0) + 1
        next_allowed = now + interval if good else now + max(interval, min(21600, 300 * 2 ** min(failures - 1, 8)))
        db.execute('INSERT OR REPLACE INTO engine_circuits VALUES (?,?,?,?,?)',
                   (source_id, failures, next_allowed, now if good else old[1] if old else None, detail))
        if state in {'human_verification', 'authorised_feed_required'}:
            db.execute('INSERT INTO engine_verifications(source_id,state,reason,requested) VALUES (?,?,?,?) '
                       "ON CONFLICT(source_id) DO UPDATE SET state='awaiting_review',reason=excluded.reason,requested=excluded.requested",
                       (source_id, 'awaiting_review', detail, now))
    return good


def request_retry(source_id, actor):
    row = source(source_id)
    if row.get('access_state') == 'compromised_domain':
        raise ValueError('This domain is quarantined; correct its official URL before retrying')
    with catalog.connect() as db:
        db.execute('UPDATE engine_verifications SET state=?,reviewed_by=?,reviewed=? WHERE source_id=?',
                   ('retry_requested', actor, time.time(), source_id))
        db.execute('UPDATE engine_circuits SET next_allowed=0 WHERE source_id=?', (source_id,))
    return enqueue('source', source_id, manual=True)


def profile(source_id):
    with catalog.connect() as db:
        row = db.execute('SELECT profile FROM engine_connectors WHERE source_id=?', (source_id,)).fetchone()
    return json.loads(row[0]) if row else {'mode': 'http' if source(source_id).get('district') else 'auto', 'actions': []}


def snapshot(kind, data):
    with catalog.connect() as db:
        db.execute('INSERT OR REPLACE INTO engine_snapshots VALUES (?,?,?)', (kind, json.dumps(data), time.time()))


def overview():
    with catalog.connect() as db:
        jobs = db.execute('SELECT id,kind,source_id,state,attempts,started,finished,detail FROM engine_jobs ORDER BY created DESC LIMIT 100').fetchall()
        verify = db.execute('SELECT source_id,state,reason,requested FROM engine_verifications ORDER BY requested DESC').fetchall()
        circuits = db.execute('SELECT source_id,failures,next_allowed,last_success,detail FROM engine_circuits').fetchall()
        snapshots = {kind: {'data': json.loads(data), 'checked': checked} for kind, data, checked in db.execute('SELECT * FROM engine_snapshots')}
        counts = dict(db.execute('SELECT state,COUNT(*) FROM engine_jobs GROUP BY state'))
        connectors = {source_id: json.loads(profile) for source_id, profile in db.execute('SELECT source_id,profile FROM engine_connectors')}
    defaults = {row['id']: {'mode': 'http' if row.get('district') else 'auto', 'actions': []} for row in registry.SOURCES}
    return {'counts': counts, 'jobs': [dict(zip(('id','kind','source_id','state','attempts','started','finished','detail'), row)) for row in jobs],
            'verifications': [dict(zip(('source_id','state','reason','requested'), row)) for row in verify],
            'circuits': [dict(zip(('source_id','failures','next_allowed','last_success','detail'), row)) for row in circuits],
            'snapshots': snapshots, 'schedules_seconds': INTERVALS, 'connectors': defaults | connectors,
            'storage': 'PostgreSQL catalogue' if catalog.database.postgres_enabled() else 'SQLite single-host catalogue (PostgreSQL is available through configuration)'}
