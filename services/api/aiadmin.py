"""Operator controls for Claude: encrypted versioned keys, live verification, fallback, audit and usage reports.

Keys at rest are encrypted with TENDERGURU_MASTER_KEY (a Fernet key, kept outside the database, for example in
AWS Secrets Manager). Without it, in-app key storage is switched off and only the environment key is used.
Nothing here ever returns, logs or audits a full key: only the last four characters.
"""
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from . import ai
from .catalog import connect, today

ROLES = ('primary', 'fallback')
KEY_SHAPE = re.compile(r'^sk-ant-[A-Za-z0-9_\-]{16,300}$')
MAX_REAUTH_FAILURES = 5
STALE_RESERVATION_MINUTES = 15
GROUPS = {'model': 'model', 'feature': 'feature', 'user': 'COALESCE(u.email, \'(system)\')', 'day': 'day'}


class AdminError(ai.AIError):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


def initialize_admin(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS ai_keys (id INTEGER PRIMARY KEY, role TEXT NOT NULL CHECK (role IN ('primary','fallback')),
        version INTEGER NOT NULL, ciphertext TEXT NOT NULL, last4 TEXT NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('active','retired')), created_by INTEGER, created_at TEXT NOT NULL,
        verified_at TEXT, UNIQUE (role, version));
    CREATE UNIQUE INDEX IF NOT EXISTS ai_keys_one_active ON ai_keys(role) WHERE status='active';
    CREATE TABLE IF NOT EXISTS admin_audit (id INTEGER PRIMARY KEY, user_id INTEGER, action TEXT NOT NULL, detail TEXT NOT NULL,
        created_at TEXT NOT NULL);
    """)


# ---------------------------------------------------------------- audit

def audit(db, user_id, action, detail=None):
    db.execute('INSERT INTO admin_audit (user_id,action,detail,created_at) VALUES (?,?,?,?)',
               (user_id, action, json.dumps(detail or {}, default=str), ai.now()))


def read_audit(limit=100):
    with connect() as db:
        rows = db.execute('SELECT a.id,COALESCE(u.email,\'(system)\'),a.action,a.detail,a.created_at FROM admin_audit a '
                          'LEFT JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT ?', (min(limit, 500),)).fetchall()
    return [{'id': r[0], 'actor': r[1], 'action': r[2], 'detail': json.loads(r[3]), 'at': r[4]} for r in rows]


def check_reauth_allowed(db, user_id):
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat(timespec='seconds')
    failures = db.execute("SELECT COUNT(*) FROM admin_audit WHERE user_id=? AND action='reauth_failed' AND created_at>?",
                          (user_id, cutoff)).fetchone()[0]
    if failures >= MAX_REAUTH_FAILURES:
        raise AdminError('Too many wrong passwords. Wait ten minutes before trying again.', 429)


# ---------------------------------------------------------------- encrypted keys

def _fernet():
    secret = os.environ.get('TENDERGURU_MASTER_KEY', '').strip()
    if not secret:
        return None
    from cryptography.fernet import Fernet
    try:
        return Fernet(secret.encode())
    except ValueError:
        return None


def can_store_keys():
    return _fernet() is not None


def clean_key(value):
    key = (value or '').strip()
    if not KEY_SHAPE.match(key):
        raise AdminError('That does not look like an Anthropic API key (it should start with sk-ant-).', 422)
    return key


def _row(db, role):
    return db.execute("SELECT id,version,ciphertext,last4,created_by,created_at,verified_at FROM ai_keys "
                      "WHERE role=? AND status='active'", (role,)).fetchone()


def key_status():
    """Masked view of every key. Safe to send to the operator's browser."""
    out = {'can_store_keys': can_store_keys(), 'environment_key_present': bool(os.environ.get('ANTHROPIC_API_KEY'))}
    with connect() as db:
        for role in ROLES:
            row = _row(db, role)
            out[role] = None if not row else {'version': row[1], 'masked': 'sk-ant-…' + row[3], 'added_at': row[5],
                                              'verified_at': row[6]}
    return out


def store_key(user_id, role, key, expected_version, verified_at):
    """Activate a new key version. Fails if another operator changed this role since the form was loaded."""
    if role not in ROLES:
        raise AdminError('Unknown key role.', 422)
    fernet = _fernet()
    if fernet is None:
        raise AdminError('Storing keys in the app needs TENDERGURU_MASTER_KEY to be set by the operator. '
                         'Until then, use the environment or Secrets Manager.')
    ciphertext = fernet.encrypt(key.encode()).decode()
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        current = _row(db, role)
        if (current[1] if current else 0) != expected_version:
            raise AdminError('Another operator changed this key. Reload the page and try again.')
        top = db.execute('SELECT COALESCE(MAX(version),0) FROM ai_keys WHERE role=?', (role,)).fetchone()[0]
        db.execute("UPDATE ai_keys SET status='retired' WHERE role=? AND status='active'", (role,))
        db.execute('INSERT INTO ai_keys (role,version,ciphertext,last4,status,created_by,created_at,verified_at) '
                   "VALUES (?,?,?,?,'active',?,?,?)", (role, top + 1, ciphertext, key[-4:], user_id, ai.now(), verified_at))
        audit(db, user_id, 'key_activated', {'role': role, 'version': top + 1, 'last4': key[-4:], 'replaced': current[1] if current else None})
    return top + 1


def revoke_key(user_id, role, expected_version):
    if role not in ROLES:
        raise AdminError('Unknown key role.', 422)
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        current = _row(db, role)
        if not current or current[1] != expected_version:
            raise AdminError('That key version is no longer active. Reload the page.')
        db.execute("UPDATE ai_keys SET status='retired' WHERE id=?", (current[0],))
        audit(db, user_id, 'key_revoked', {'role': role, 'version': current[1], 'last4': current[3]})


def credentials():
    """Keys to try, in order: stored primary, environment key, stored fallback. The key is read fresh on every
    request, so a rotation takes effect immediately with no cache to invalidate."""
    found, fernet = [], _fernet()
    with connect() as db:
        rows = {role: _row(db, role) for role in ROLES}
    if rows['primary'] and fernet:
        found.append({'source': 'stored primary v%d' % rows['primary'][1], 'key': fernet.decrypt(rows['primary'][2].encode()).decode()})
    if os.environ.get('ANTHROPIC_API_KEY'):
        found.append({'source': 'environment', 'key': os.environ['ANTHROPIC_API_KEY']})
    if rows['fallback'] and fernet:
        found.append({'source': 'stored fallback v%d' % rows['fallback'][1], 'key': fernet.decrypt(rows['fallback'][2].encode()).decode()})
    return found


class FailoverProvider:
    """Uses the first key Anthropic accepts. Falls back only when a key is rejected as unauthorised,
    never on rate limits or outages, so one failing key cannot silently drain a second account."""

    def __init__(self, model, creds):
        self.model, self.creds = model, creds

    def _run(self, method, *args):
        last = None
        for index, cred in enumerate(self.creds):
            try:
                return getattr(ai.AnthropicProvider(self.model, cred['key']), method)(*args)
            except ai.AIUnavailable as error:
                last = error
                with connect() as db:
                    audit(db, None, 'key_rejected', {'source': cred['source'], 'next': index + 1 < len(self.creds)})
        raise last

    def complete(self, *args):
        return self._run('complete', *args)

    def chat(self, *args):
        return self._run('chat', *args)


# ---------------------------------------------------------------- live test

def run_live_test(user_id, key, model):
    """One tiny real request. Returns details on success; raises AdminError with a plain reason otherwise."""
    import anthropic
    started = time.monotonic()
    try:
        client = anthropic.Anthropic(api_key=key, timeout=30.0, max_retries=1)
        response = client.messages.create(model=model, max_tokens=16, messages=[{'role': 'user', 'content': 'Reply with the word ok.'}])
    except anthropic.AuthenticationError:
        raise AdminError('Anthropic rejected this key.', 422) from None
    except anthropic.PermissionDeniedError:
        raise AdminError('This key is not allowed to use the chosen model.', 422) from None
    except anthropic.NotFoundError:
        raise AdminError('The chosen model is not available to this key.', 422) from None
    except anthropic.RateLimitError:
        raise AdminError('Anthropic is rate limiting this key. Try again shortly.', 429) from None
    except (anthropic.APIStatusError, anthropic.APIConnectionError):
        raise AdminError('Anthropic could not be reached. Try again shortly.', 502) from None
    usage = ai.Usage(response.usage.input_tokens or 0, response.usage.output_tokens or 0)
    with connect() as db:  # tests are billed like everything else, so they appear in usage and cost
        db.execute("INSERT INTO ai_ledger (user_id,day,feature,model,status,reserved_usd,cost_usd,input_tokens,output_tokens,"
                   "cache_read_tokens,created_at) VALUES (?,?,?,?,'settled','0',?,?,?,0,?)",
                   (user_id, today().isoformat(), 'admin_test', model, str(ai.cost_usd(model, usage)),
                    usage.input_tokens, usage.output_tokens, ai.now()))
    return {'ok': True, 'model': model, 'milliseconds': int((time.monotonic() - started) * 1000),
            'input_tokens': usage.input_tokens, 'output_tokens': usage.output_tokens}


# ---------------------------------------------------------------- reports and reconciliation

def reconcile():
    """Release reservations whose request never finished (crash or timeout). Returns how many were released."""
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=STALE_RESERVATION_MINUTES)).isoformat(timespec='seconds')
    with connect() as db:
        count = db.execute("UPDATE ai_ledger SET status='failed',cost_usd='0' WHERE status='reserved' AND created_at<?", (cutoff,)).rowcount
        if count:
            audit(db, None, 'reservations_released', {'count': count})
    return count


def usage_report(group, month=None):
    if group not in GROUPS:
        raise AdminError('Group by model, feature, user or day.', 422)
    month = month or today().isoformat()[:7]
    column = GROUPS[group]
    with connect() as db:
        rows = db.execute(
            'SELECT %s AS label,COUNT(*),COALESCE(SUM(input_tokens),0),COALESCE(SUM(output_tokens),0),COALESCE(SUM(cache_read_tokens),0),'
            'GROUP_CONCAT(cost_usd) FROM ai_ledger l LEFT JOIN users u ON u.id=l.user_id '
            "WHERE l.status='settled' AND l.day LIKE ? GROUP BY label ORDER BY label LIMIT 200" % column, (month + '-%',)).fetchall()
    return {'month': month, 'group': group, 'rows': [
        {'label': r[0], 'requests': r[1], 'input_tokens': r[2], 'output_tokens': r[3], 'cached_tokens': r[4],
         'cost_usd': str(sum((Decimal(c) for c in (r[5] or '').split(',') if c), Decimal(0)).quantize(Decimal('.000001')))}
        for r in rows]}
