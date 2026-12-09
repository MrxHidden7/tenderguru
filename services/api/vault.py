"""Private document vault: a user's own files (bid drafts, addenda, certificates), optionally tied to a tender,
searchable by their text.

Only PDFs (with a text layer) and plain text are stored. Files live inside the database, so the nightly backup and the
off-server copy include them. Nothing here is shared between users; every query is scoped to the owner.
"""
import hashlib
import json
import re
from datetime import datetime, timezone

MAX_BYTES = 10 * 1024 * 1024
MAX_DOCS = 100
MAX_TOTAL_BYTES = 200 * 1024 * 1024
TEXT_SUFFIXES = ('.txt', '.md', '.csv')
MAX_PAGES = 400


class VaultError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def initialize(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS vault_docs (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        tender_id TEXT REFERENCES tenders(id) ON DELETE SET NULL, name TEXT NOT NULL, mime TEXT NOT NULL, size INTEGER NOT NULL,
        sha256 TEXT NOT NULL, pages TEXT NOT NULL, searchable INTEGER NOT NULL, data BLOB NOT NULL, created_at TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS vault_user ON vault_docs(user_id, tender_id);
    """)


def clean_name(name):
    base = re.split(r'[\\/]', name or '')[-1]
    base = re.sub(r'[\x00-\x1f\x7f"<>:|?*]', '', base).strip(' .')
    return base[:120] or 'document'


def read_text(name, data):
    """Return (mime, pages). Raises VaultError for anything that is not a text-layer PDF or plain text."""
    if data.startswith(b'%PDF'):
        from . import ai
        try:
            pages = ai.extract_pages(data)
        except ai.DocumentError as error:
            raise VaultError(422, str(error)) from None
        return 'application/pdf', pages[:MAX_PAGES]
    if name.lower().endswith(TEXT_SUFFIXES) and b'\x00' not in data:
        try:
            text = data.decode('utf-8')
        except UnicodeDecodeError:
            raise VaultError(422, 'Text files must be UTF-8.') from None
        return 'text/plain', [text]
    raise VaultError(415, 'Only PDF files with selectable text, and .txt, .md or .csv files, can be stored.')


def add(db, user_id, name, data, tender_id=None):
    if not data:
        raise VaultError(422, 'The file is empty.')
    if len(data) > MAX_BYTES:
        raise VaultError(413, f'Files can be up to {MAX_BYTES // (1024 * 1024)} MB.')
    count, total = db.execute('SELECT COUNT(*), COALESCE(SUM(size),0) FROM vault_docs WHERE user_id=?', (user_id,)).fetchone()
    if count >= MAX_DOCS:
        raise VaultError(409, f'Your vault holds up to {MAX_DOCS} files. Delete some first.')
    if total + len(data) > MAX_TOTAL_BYTES:
        raise VaultError(409, 'Your vault is full. Delete some files first.')
    if tender_id is not None and not db.execute('SELECT 1 FROM tenders WHERE id=?', (tender_id,)).fetchone():
        raise VaultError(404, 'Tender not found.')
    name = clean_name(name)
    mime, pages = read_text(name, data)
    digest = hashlib.sha256(data).hexdigest()
    if db.execute('SELECT 1 FROM vault_docs WHERE user_id=? AND sha256=? AND tender_id IS ?', (user_id, digest, tender_id)).fetchone():
        raise VaultError(409, 'You already stored this exact file.')
    doc_id = db.execute('INSERT INTO vault_docs(user_id,tender_id,name,mime,size,sha256,pages,searchable,data,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)',
                        (user_id, tender_id, name, mime, len(data), digest, json.dumps(pages), 1,
                         data, datetime.now(timezone.utc).isoformat(timespec='seconds'))).lastrowid
    return {'id': doc_id, 'name': name, 'mime': mime, 'size': len(data), 'pages': len(pages), 'tender_id': tender_id}


def listing(db, user_id, tender_id=None):
    sql = 'SELECT id,name,mime,size,tender_id,created_at,pages FROM vault_docs WHERE user_id=?'
    args = [user_id]
    if tender_id:
        sql += ' AND tender_id=?'
        args.append(tender_id)
    rows = db.execute(sql + ' ORDER BY id DESC', args).fetchall()
    return [{'id': i, 'name': n, 'mime': m, 'size': s, 'tender_id': t, 'created_at': c, 'pages': len(json.loads(p))}
            for i, n, m, s, t, c, p in rows]


def fetch(db, user_id, doc_id):
    row = db.execute('SELECT name,mime,data FROM vault_docs WHERE id=? AND user_id=?', (doc_id, user_id)).fetchone()
    if not row:
        raise VaultError(404, 'Document not found.')
    return row


def remove(db, user_id, doc_id):
    if not db.execute('DELETE FROM vault_docs WHERE id=? AND user_id=?', (doc_id, user_id)).rowcount:
        raise VaultError(404, 'Document not found.')
    return {'deleted': True}


def search(db, user_id, query, tender_id=None, limit_docs=20, per_doc=3):
    terms = [t for t in re.split(r'\s+', (query or '').casefold().strip()) if t]
    if not terms or len(query) > 200:
        raise VaultError(422, 'Type 1 to 200 characters to search for.')
    sql = 'SELECT id,name,tender_id,pages FROM vault_docs WHERE user_id=?'
    args = [user_id]
    if tender_id:
        sql += ' AND tender_id=?'
        args.append(tender_id)
    results = []
    for doc_id, name, tender, raw in db.execute(sql + ' ORDER BY id DESC', args):
        hits = []
        for number, text in enumerate(json.loads(raw), start=1):
            flat = ' '.join(text.split())
            lower = flat.casefold()
            if all(term in lower for term in terms):
                at = lower.find(terms[0])
                start = max(0, at - 90)
                hits.append({'page': number, 'snippet': ('…' if start else '') + flat[start:at + 160] + ('…' if at + 160 < len(flat) else '')})
                if len(hits) >= per_doc:
                    break
        if hits:
            results.append({'id': doc_id, 'name': name, 'tender_id': tender, 'hits': hits})
            if len(results) >= limit_docs:
                break
    return results
