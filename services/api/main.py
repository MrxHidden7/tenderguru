import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request, Response
import re
from html import escape as html_escape
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from decimal import Decimal

from pydantic import BaseModel, Field, StringConstraints
from typing_extensions import Annotated

from .assistant import ask_claude, scoped_records
from .awards import Award, find_awards
from .import_bankura import parse, store_rows
from .budget import budget as compute_budget
from .sharing import FORMATS, MAX_BULK, PUBLIC_FIELDS, bulk_text, channels, share_text, short_date
from .registry import (CATEGORIES, DISTRICT_REGISTRY, HIERARCHY, SOURCES, coverage_summary, resolve_district)
from .catalog import ROOT, DISTRICTS, DEPARTMENTS, SOURCE, connect, decorate, initialize, today


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield


app = FastAPI(title='TenderGuru API', lifespan=lifespan)
web = ROOT / 'apps/web'
app.mount('/assets', StaticFiles(directory=web), name='assets')


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def user(request):
    token = request.cookies.get('tg_session')
    if not token:
        return None
    with connect() as db:
        return db.execute('SELECT u.id,u.email FROM sessions s JOIN users u ON u.id=s.user_id '
                          'WHERE s.digest=? AND s.expires>?', (digest(token), int(time.time()))).fetchone()


def current_user(request):
    found = user(request)
    if not found:
        raise HTTPException(401, 'Sign in to access saved tenders.')
    return found


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=1,
                          maxmem=64 * 1024**2).hex()


class Credentials(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=254, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')]
    password: Annotated[str, StringConstraints(min_length=12, max_length=128)]


@app.middleware('http')
async def security_headers(request, call_next):
    if request.method in {'POST', 'PUT', 'DELETE'}:
        origin = request.headers.get('origin')
        expected = os.environ.get('TENDERGURU_ORIGIN', str(request.base_url).rstrip('/'))
        if origin and origin != expected:
            return Response(status_code=403)
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers['Content-Security-Policy'] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response


@app.get('/workspace')
@app.get('/awards')
@app.get('/assistant')
@app.get('/admin')
@app.get('/')
@app.get('/tenders/{tender_id}')
def page(request: Request, tender_id: str | None = None):
    if tender_id is None:
        return FileResponse(web / 'index.html')
    with connect() as db:
        found = db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()
    if found is None:
        return FileResponse(web / 'index.html', status_code=404)
    return HTMLResponse(with_social_tags((web / 'index.html').read_text(encoding='utf-8'),
                                         decorate(json.loads(found[0])), public_base(request)))


def public_base(request):
    return os.environ.get('TENDERGURU_PUBLIC_URL', str(request.base_url)).rstrip('/')


def with_social_tags(html, tender, base):
    """Insert tender-specific title, description, canonical and Open Graph tags."""
    esc = lambda value: html_escape(str(value), quote=True)
    url = base + '/tenders/' + tender['id']
    title = f"{tender['title']} · {tender['reference']}"
    parts = [tender['district'], tender['department'], tender['budget']['label'] +
             (' ' + tender['budget']['display'] if tender['budget'].get('display') else ''),
             'Closes ' + short_date(tender['closes']), 'Status ' + tender['status']]
    description = ' · '.join(parts)
    tags = (f'<title>{esc(title)} · TenderGuru</title>'
            f'<meta name="description" content="{esc(description)}">'
            f'<link rel="canonical" href="{esc(url)}">'
            f'<meta property="og:type" content="article"><meta property="og:site_name" content="TenderGuru">'
            f'<meta property="og:title" content="{esc(title)}">'
            f'<meta property="og:description" content="{esc(description)}">'
            f'<meta property="og:url" content="{esc(url)}">'
            f'<meta name="twitter:card" content="summary">')
    html = re.sub(r'<title>.*?</title>', '', html, count=1, flags=re.S)
    html = re.sub(r'<meta name="description"[^>]*>', '', html, count=1)
    return html.replace('</head>', tags + '</head>', 1)


@app.get('/api/health')
def health():
    with connect() as db:
        db.execute('SELECT 1').fetchone()
    return {'status': 'ok'}


@app.get('/api/metadata')
def metadata():
    return {'districts': DISTRICTS, 'departments': DEPARTMENTS,
            'source': SOURCE, 'snapshot': '2026-12-09'}


@app.get('/api/districts')
def districts():
    return DISTRICT_REGISTRY


@app.get('/api/departments')
def departments():
    return {'departments': DEPARTMENTS, 'hierarchy': HIERARCHY,
            'note': 'Initial registry of 54 departments; reconcile with the official wb.gov.in directory.'}


@app.get('/api/categories')
def categories():
    return CATEGORIES


@app.get('/api/sources')
def source_registry():
    return {'summary': coverage_summary(), 'sources': SOURCES}


@app.get('/api/budget')
def budget_preview(official: Decimal | None = None, emd: Decimal | None = None,
                   emd_percentage: Decimal | None = None,
                   emd_kind: Literal['unknown', 'proportional', 'fixed', 'capped', 'ambiguous', 'exempt'] = 'unknown'):
    try:
        return compute_budget(official, emd, emd_percentage, emd_kind)
    except ValueError as error:
        raise HTTPException(422, str(error))


@app.get('/api/tenders')
def tenders(request: Request, q: str = '', district: str = '', department: str = '',
            status: Literal['', 'Open', 'Upcoming', 'Closed', 'Cancellation notice', 'Corrigendum'] = '', saved: bool = False,
            sort: Literal['closing', 'latest'] = 'closing',
            closes_from: date | None = None, closes_to: date | None = None,
            budget_min: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
            budget_max: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
            budget_type: Literal['', 'official', 'estimated', 'missing'] = '',
            published_within: Annotated[int | None, Query(ge=0, le=3650)] = None,
            closing_within: Annotated[int | None, Query(ge=0, le=3650)] = None,
            emd_min: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
            emd_max: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
            zero_emd: bool = False):
    """Filter tenders. district and department accept comma-separated lists;
    district aliases (e.g. Calcutta) resolve to the canonical name."""
    if ((closes_from and closes_to and closes_from > closes_to)
            or (budget_min is not None and budget_max is not None and budget_min > budget_max)
            or (emd_min is not None and emd_max is not None and emd_min > emd_max)):
        raise HTTPException(422, 'The minimum filter value must be at or below the maximum.')
    districts = {resolve_district(part) or part.strip().casefold() for part in district.split(',') if part.strip()}
    districts = {name.casefold() for name in districts}
    departments = {part.strip().casefold() for part in department.split(',') if part.strip()}
    current = today()
    account = current_user(request) if saved else None
    with connect() as db:
        if account:
            records = db.execute('SELECT t.data FROM tenders t JOIN saved s ON t.id=s.tender_id WHERE s.user_id=?', (account[0],))
        else:
            records = db.execute('SELECT data FROM tenders')
        rows = [decorate(json.loads(row[0])) for row in records]
    terms = q.casefold().split()
    results = []
    for row in rows:
        if (districts and row['district'].casefold() not in districts
                or departments and row['department'].casefold() not in departments
                or status and row['status'] != status):
            continue
        closes = date.fromisoformat(row['closes'])
        if (closes_from and closes < closes_from) or (closes_to and closes > closes_to):
            continue
        if published_within is not None and not 0 <= (current - date.fromisoformat(row['opens'])).days <= published_within:
            continue
        if closing_within is not None and not 0 <= (closes - current).days <= closing_within:
            continue
        emd = row.get('emd')
        if zero_emd and emd != 0:
            continue
        if emd_min is not None or emd_max is not None:
            if emd is None or (emd_min is not None and Decimal(str(emd)) < emd_min) \
                    or (emd_max is not None and Decimal(str(emd)) > emd_max):
                continue
        budget = row['budget']
        if budget_type and budget['label'] != {'official':'Official Budget',
                                                'estimated':'Estimated Budget',
                                                'missing':'Budget Not Disclosed'}[budget_type]:
            continue
        if budget_min is not None or budget_max is not None:
            if budget['amount'] is None:
                continue
            amount = Decimal(budget['amount'])
            if (budget_min is not None and amount < budget_min) or (budget_max is not None and amount > budget_max):
                continue
        searchable = ' '.join(row[key] for key in ('title', 'reference', 'department', 'district')).casefold()
        if all(term in searchable for term in terms):
            results.append(row)
    key = 'opens' if sort == 'latest' else 'closes'
    return sorted(results, key=lambda row: (row[key], row['id']), reverse=sort == 'latest')


@app.get('/api/tenders/{tender_id}')
def tender(tender_id: str):
    with connect() as db:
        result = db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()
    if not result:
        raise HTTPException(404, 'Tender not found.')
    return decorate(json.loads(result[0]))


def load_tender(tender_id):
    with connect() as db:
        result = db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()
    if not result:
        raise HTTPException(404, 'Tender not found.')
    return decorate(json.loads(result[0]))


@app.get('/api/tenders/{tender_id}/share')
def share(tender_id: str, request: Request, format: Literal['quick', 'detailed', 'custom'] = 'quick',
          fields: str = ''):
    """Public share payload: message text plus WhatsApp, Telegram and email links."""
    tender = load_tender(tender_id)
    if format == 'custom':
        chosen = tuple(part for part in fields.split(',') if part)
        if not chosen or any(part not in PUBLIC_FIELDS for part in chosen):
            raise HTTPException(422, 'Choose one or more of: ' + ', '.join(PUBLIC_FIELDS) + '.')
    else:
        chosen = FORMATS[format]
    base = public_base(request)
    text = share_text(tender, base, chosen)
    return {'text': text, 'url': base + '/tenders/' + tender['id'], 'channels': channels(text, base + '/tenders/' + tender['id']),
            'fields': list(chosen)}


class BulkShare(BaseModel):
    ids: Annotated[list[Annotated[str, StringConstraints(min_length=1, max_length=40)]], Field(min_length=1, max_length=MAX_BULK)]


@app.post('/api/share/bulk')
def share_bulk(body: BulkShare, request: Request):
    tenders = [load_tender(tender_id) for tender_id in dict.fromkeys(body.ids)]
    text = bulk_text(tenders, public_base(request))
    return {'text': text, 'count': len(tenders), 'channels': channels(text, None, 'TenderGuru tender shortlist')}


@app.get('/api/session')
def session(request: Request):
    account = user(request)
    return {'email': account[1] if account else None, 'admin': bool(account and is_admin(account[0]))}


@app.post('/api/session/{action}')
def authenticate(action: Literal['signup', 'login'], body: Credentials, response: Response):
    email = body.email.casefold()
    with connect() as db:
        if action == 'signup':
            salt = secrets.token_hex(16)
            value = salt + ':' + password_hash(body.password, salt)
            try:
                account_id = db.execute('INSERT INTO users(email,password) VALUES (?,?)', (email,value)).lastrowid
            except sqlite3.IntegrityError:
                raise HTTPException(409, 'Account already exists.')
        else:
            row = db.execute('SELECT id,password FROM users WHERE email=?', (email,)).fetchone()
            salt, expected = row[1].split(':') if row else ('00' * 16, '00' * 64)
            if not hmac.compare_digest(password_hash(body.password, salt), expected) or not row:
                raise HTTPException(401, 'Email or password is incorrect.')
            account_id = row[0]
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        db.execute('DELETE FROM sessions WHERE expires<=?', (now,))
        db.execute('INSERT INTO sessions VALUES (?,?,?)', (digest(token), account_id, now + 86400))
    response.set_cookie('tg_session', token, max_age=86400, httponly=True, samesite='lax',
                        secure=os.environ.get('TENDERGURU_SECURE_COOKIE') == '1')
    return {'email': email}


@app.delete('/api/session')
def logout(request: Request, response: Response):
    token = request.cookies.get('tg_session')
    if token:
        with connect() as db:
            db.execute('DELETE FROM sessions WHERE digest=?', (digest(token),))
    response.delete_cookie('tg_session')
    return {'email': None}


@app.put('/api/saved/{tender_id}')
def save_tender(tender_id: str, request: Request):
    account = current_user(request)
    tender(tender_id)
    with connect() as db:
        db.execute('INSERT OR IGNORE INTO saved VALUES (?,?)', (account[0], tender_id))
    return {'saved': True}


@app.delete('/api/saved/{tender_id}')
def unsave_tender(tender_id: str, request: Request):
    account = current_user(request)
    with connect() as db:
        db.execute('DELETE FROM saved WHERE user_id=? AND tender_id=?', (account[0], tender_id))
    return {'saved': False}


def is_admin(user_id):
    with connect() as db:
        return db.execute('SELECT 1 FROM admins WHERE user_id=?', (user_id,)).fetchone() is not None


def operator(request):
    account = current_user(request)
    if not is_admin(account[0]):
        raise HTTPException(403, 'Operator access is required.')
    return account


@app.get('/api/awards')
def award_directory(q: str = '', district: str = '', department: str = '', category: str = ''):
    return find_awards(q, district, department, category)


class AwardQuestion(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=800)]
    scope: Literal['awards', 'tenders'] = 'awards'
    tender_id: str = Field(default='', max_length=30)
    district: str = Field(default='', max_length=100)
    department: str = Field(default='', max_length=150)


@app.post('/api/assistant')
def ask(body: AwardQuestion, request: Request):
    account = current_user(request)
    rows = scoped_records(body.question, body.district, body.department, body.scope, body.tender_id)
    if not rows:
        return {'answer': f'No verified {body.scope} match those filters in the current catalogue.', 'evidence': []}
    if body.scope == 'tenders' and body.tender_id:
        return ask_claude(body.question, rows, account[0], document=rows[0]['document'])
    return ask_claude(body.question, rows, account[0])


class BankuraImport(BaseModel):
    html: str = Field(min_length=1, max_length=1_000_000)
    checked: date


class AwardImport(BaseModel):
    awards: list[Award] = Field(min_length=1, max_length=250)


def audit_import(db, kind, count, user_id):
    db.execute('INSERT INTO import_log(kind,imported_at,records,user_id) VALUES (?,?,?,?)',
               (kind, datetime.now(timezone.utc).isoformat(), count, user_id))


@app.get('/api/admin/sources')
def sources(request: Request):
    operator(request)
    with connect() as db:
        counts = {table: db.execute(query).fetchone()[0] for table, query in {
            'tenders': 'SELECT COUNT(*) FROM tenders',
            'awards': 'SELECT COUNT(*) FROM awards',
        }.items()}
        runs = db.execute('SELECT district,checked_at,records,error FROM source_runs ORDER BY id DESC LIMIT 20').fetchall()
        logs = db.execute('SELECT kind, imported_at, records FROM import_log ORDER BY id DESC LIMIT 20').fetchall()
    registry = json.loads((ROOT / 'data/sources.json').read_text())
    return {'counts': counts, 'registry': registry,
            'syncs': [dict(district=d, checked_at=t, records=n, error=e) for d,t,n,e in runs],
            'imports': [dict(kind=kind, imported_at=timestamp, records=count)
                                         for kind, timestamp, count in logs]}


@app.post('/api/admin/bankura')
def import_notices(body: BankuraImport, request: Request):
    account = operator(request)
    try:
        rows = parse(body.html.encode(), body.checked)
    except (ValueError, TypeError, SyntaxError) as error:
        raise HTTPException(422, 'The capture did not contain a valid Bankura tender table.') from error
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        store_rows(db, rows)
        audit_import(db, 'Bankura notices', len(rows), account[0])
    return {'records': len(rows)}


@app.post('/api/admin/awards')
def import_awards(body: AwardImport, request: Request):
    account = operator(request)
    if len({award.id for award in body.awards}) != len(body.awards):
        raise HTTPException(422, 'Award IDs must be unique within an import.')
    with connect() as db:
        db.executemany('INSERT INTO awards VALUES (?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',
                       [(award.id, award.model_dump_json()) for award in body.awards])
        audit_import(db, 'Contract awards', len(body.awards), account[0])
    return {'records': len(body.awards)}


@app.get('/api/deadlines')
def deadline_alerts(request: Request):
    account = current_user(request)
    first_day = today()
    last_day = first_day + timedelta(days=7)
    with connect() as db:
        records = db.execute('SELECT t.data FROM tenders t JOIN saved s ON t.id=s.tender_id WHERE s.user_id=?',
                             (account[0],))
        results = []
        for (data,) in records:
            row = json.loads(data)
            due = date.fromisoformat(row['closes'])
            if first_day <= due <= last_day and row.get('notice_type', 'Tender notice') == 'Tender notice':
                results.append(decorate(row))
    return sorted(results, key=lambda row: (row['closes'], row['id']))


@app.get('/api/calendar/{tender_id}')
def calendar_file(tender_id: str):
    row = tender(tender_id)

    def safe(value):
        return value.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\\n')

    lines = [
        'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//TenderGuru//Tender deadlines//EN',
        'BEGIN:VEVENT', 'UID:' + safe(row['id']) + '@tenderguru',
        'DTSTAMP:' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'),
        'DTSTART;VALUE=DATE:' + date.fromisoformat(row['closes']).strftime('%Y%m%d'),
        'SUMMARY:' + safe('Listing closes: ' + row['title']),
        'DESCRIPTION:' + safe('Confirm actual bid submission time in the official notice.'),
        'URL:' + row['document'], 'END:VEVENT', 'END:VCALENDAR', '',
    ]
    return Response('\r\n'.join(lines), media_type='text/calendar',
                    headers={'Content-Disposition': 'attachment; filename="tender-deadline.ics"'})


class CompanyProfile(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]
    district: str = Field(default='', max_length=100)
    trades: str = Field(default='', max_length=500)


@app.get('/api/workspace')
def workspace(request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        profile = db.execute('SELECT name,district,trades FROM company_profiles WHERE user_id=?', (uid,)).fetchone()
        bids = db.execute('SELECT t.data,b.stage FROM bids b JOIN tenders t ON t.id=b.tender_id WHERE b.user_id=? ORDER BY b.tender_id', (uid,)).fetchall()
    return {'profile': dict(zip(('name','district','trades'), profile)) if profile else {},
            'bids': [dict(tender=decorate(json.loads(data)), stage=stage) for data,stage in bids]}


@app.put('/api/workspace/profile')
def update_profile(request: Request, body: CompanyProfile):
    uid = current_user(request)[0]
    with connect() as db:
        db.execute('INSERT INTO company_profiles VALUES (?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET name=excluded.name,district=excluded.district,trades=excluded.trades',
                   (uid,body.name,body.district,body.trades))
    return body


class BidStage(BaseModel):
    stage: Literal['Considering','Preparing','Submitted','Won','Lost']


@app.put('/api/workspace/bids/{tender_id}')
def set_stage(request: Request, tender_id: str, body: BidStage):
    uid = current_user(request)[0]
    tender(tender_id)
    with connect() as db:
        db.execute('INSERT INTO bids VALUES (?,?,?) ON CONFLICT(user_id,tender_id) DO UPDATE SET stage=excluded.stage',
                   (uid,tender_id,body.stage))
    return body
