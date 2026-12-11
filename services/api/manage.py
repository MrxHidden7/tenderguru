"""Operator tools: user accounts, hiding bad listings, and the health of each district source."""
from datetime import datetime, timedelta, timezone

from .source_access import BLOCKED_MESSAGE


class ManageError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def initialize(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS hidden_tenders (tender_id TEXT PRIMARY KEY REFERENCES tenders(id) ON DELETE CASCADE,
        reason TEXT NOT NULL, hidden_by INTEGER, hidden_at TEXT NOT NULL);
    """)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def users_overview(db, limit=500):
    rows = db.execute("""SELECT u.id, u.email,
        EXISTS(SELECT 1 FROM admins a WHERE a.user_id=u.id),
        EXISTS(SELECT 1 FROM email_verified v WHERE v.user_id=u.id),
        (SELECT COUNT(*) FROM saved s WHERE s.user_id=u.id), (SELECT COUNT(*) FROM bids b WHERE b.user_id=u.id),
        (SELECT COUNT(*) FROM sessions x WHERE x.user_id=u.id AND x.expires>strftime('%s','now'))
        FROM users u ORDER BY u.id DESC LIMIT ?""", (limit,)).fetchall()
    return [{'id': i, 'email': e, 'operator': bool(o), 'verified': bool(v), 'saved': s, 'bids': b, 'active_sessions': n}
            for i, e, o, v, s, b, n in rows]


def set_operator(db, actor_id, user_id, grant):
    if not db.execute('SELECT 1 FROM users WHERE id=?', (user_id,)).fetchone():
        raise ManageError(404, 'User not found.')
    if grant:
        db.execute('INSERT OR IGNORE INTO admins VALUES (?)', (user_id,))
        return {'operator': True}
    if user_id == actor_id:
        raise ManageError(409, 'You cannot remove your own operator access. Ask another operator.')
    if db.execute('SELECT COUNT(*) FROM admins').fetchone()[0] <= 1:
        raise ManageError(409, 'There must always be at least one operator.')
    db.execute('DELETE FROM admins WHERE user_id=?', (user_id,))
    return {'operator': False}


def sign_out_everywhere(db, user_id):
    if not db.execute('SELECT 1 FROM users WHERE id=?', (user_id,)).fetchone():
        raise ManageError(404, 'User not found.')
    return {'signed_out': db.execute('DELETE FROM sessions WHERE user_id=?', (user_id,)).rowcount}


def hide_tender(db, actor_id, tender_id, reason):
    reason = ' '.join((reason or '').split())
    if not 3 <= len(reason) <= 300:
        raise ManageError(422, 'Give a reason of 3 to 300 characters.')
    if not db.execute('SELECT 1 FROM tenders WHERE id=?', (tender_id,)).fetchone():
        raise ManageError(404, 'Tender not found.')
    db.execute('INSERT INTO hidden_tenders VALUES (?,?,?,?) ON CONFLICT(tender_id) DO UPDATE SET reason=excluded.reason',
               (tender_id, reason, actor_id, _now()))
    return {'hidden': True}


def unhide_tender(db, tender_id):
    if not db.execute('DELETE FROM hidden_tenders WHERE tender_id=?', (tender_id,)).rowcount:
        raise ManageError(404, 'That tender is not hidden.')
    return {'hidden': False}


def hidden_list(db):
    rows = db.execute("""SELECT h.tender_id, h.reason, h.hidden_at, json_extract(t.data,'$.title'), json_extract(t.data,'$.district')
        FROM hidden_tenders h JOIN tenders t ON t.id=h.tender_id ORDER BY h.hidden_at DESC""").fetchall()
    return [dict(zip(('id', 'reason', 'hidden_at', 'title', 'district'), row)) for row in rows]


def is_hidden(db, tender_id):
    return db.execute('SELECT 1 FROM hidden_tenders WHERE tender_id=?', (tender_id,)).fetchone() is not None


def source_jobs(db, districts, now=None):
    """Per district: when it last succeeded, how many runs in a row have failed, and the latest error."""
    now = now or datetime.now(timezone.utc)
    out = []
    for district in districts:
        runs = db.execute('SELECT checked_at,records,error FROM source_runs WHERE district=? ORDER BY id DESC LIMIT 30', (district,)).fetchall()
        last_ok = next((r for r in runs if not r[2]), None)
        failing = 0
        for run in runs:
            if run[2]:
                failing += 1
            else:
                break
        last_error = next((r for r in runs if r[2]), None)
        age_hours = None
        if last_ok:
            try:
                stamp = datetime.fromisoformat(last_ok[0].replace('Z', '+00:00'))
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=timezone.utc)
                age_hours = round((now - stamp) / timedelta(hours=1), 1)
            except ValueError:
                pass
        state = 'never run' if not runs else 'failing' if failing >= 3 else 'stale' if age_hours is None or age_hours > 18 else 'ok'
        if runs and runs[0][2] == BLOCKED_MESSAGE:
            state = 'blocked'
        out.append({'district': district, 'state': state, 'last_success': last_ok[0] if last_ok else None, 'last_records': last_ok[1] if last_ok else None,
                    'hours_since_success': age_hours, 'failing_in_a_row': failing, 'last_error': last_error[2][:300] if last_error else None,
                    'runs_recorded': len(runs)})
    return out


# ---- versioning and duplicate detection ----

MAX_VERSIONS = 20
# fields the site derives itself (rules or an operator), not what the district published
IGNORED_FOR_CHANGE = {'checked', 'category', 'categories', 'category_basis', 'department_basis', 'work_summary'}


def ensure_versions(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS tender_versions (id INTEGER PRIMARY KEY, tender_id TEXT NOT NULL, recorded_at TEXT NOT NULL, data TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS tender_versions_by_tender ON tender_versions(tender_id, id);
    """)


def record_version(db, previous, current):
    """Keep the earlier text of a notice when a re-check finds it changed (a corrigendum, a moved date, a new document)."""
    import json
    changed = {k for k in set(previous) | set(current) if k not in IGNORED_FOR_CHANGE and previous.get(k) != current.get(k)}
    if not changed:
        return False
    ensure_versions(db)
    db.execute('INSERT INTO tender_versions(tender_id,recorded_at,data) VALUES (?,?,?)', (previous['id'], _now(), json.dumps(previous)))
    db.execute('DELETE FROM tender_versions WHERE tender_id=? AND id NOT IN (SELECT id FROM tender_versions WHERE tender_id=? ORDER BY id DESC LIMIT ?)',
               (previous['id'], previous['id'], MAX_VERSIONS))
    return True


def versions(db, tender_id):
    import json
    ensure_versions(db)
    current = db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()
    if not current:
        raise ManageError(404, 'Tender not found.')
    now = json.loads(current[0])
    out = []
    for recorded_at, data in db.execute('SELECT recorded_at,data FROM tender_versions WHERE tender_id=? ORDER BY id DESC', (tender_id,)):
        old = json.loads(data)
        out.append({'recorded_at': recorded_at, 'changes': {k: {'was': old.get(k), 'now': now.get(k)}
                                                            for k in sorted(set(old) | set(now)) if k not in IGNORED_FOR_CHANGE and old.get(k) != now.get(k)}})
    return out


def _norm(text):
    import re
    return re.sub(r'[^a-z0-9]+', ' ', (text or '').casefold()).strip()


def duplicate_groups(db):
    """Different ids that look like the same notice: same district and reference, or same district, title and closing date.
    For an operator to review; nothing is merged or hidden automatically."""
    import json
    hidden = {row[0] for row in db.execute('SELECT tender_id FROM hidden_tenders')}
    by_reference, by_title = {}, {}
    for (data,) in db.execute('SELECT data FROM tenders'):
        row = json.loads(data)
        if row['id'] in hidden:
            continue
        reference = _norm(row.get('reference'))
        if len(reference) >= 5:
            key = ('portal',row.get('portal'),row['portal_tender_id']) if row.get('portal_tender_id') else (_norm(row['district']), reference)
            by_reference.setdefault(key, []).append(row)
        if not row.get('portal_tender_id'):
            by_title.setdefault((_norm(row['district']), _norm(row.get('title')), row.get('closes')), []).append(row)
    groups, seen = [], set()
    for reason, table in (('same reference', by_reference), ('same title and closing date', by_title)):
        for rows in table.values():
            ids = tuple(sorted(r['id'] for r in rows))
            if len(ids) > 1 and ids not in seen:
                seen.add(ids)
                groups.append({'reason': reason, 'tenders': [{'id': r['id'], 'title': r['title'], 'district': r['district'], 'opens': r['opens'],
                                                              'closes': r['closes'], 'reference': r.get('reference')} for r in sorted(rows, key=lambda r: r['id'])]})
    return sorted(groups, key=lambda g: g['tenders'][0]['id'])
