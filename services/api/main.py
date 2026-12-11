import csv
import functools
import hashlib
import hmac
import io
import json
import os
import secrets
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Path, Query, Request, Response
import re
from html import escape as html_escape
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from decimal import Decimal

from pydantic import BaseModel, Field, StringConstraints
from typing_extensions import Annotated

from .assistant import ask_claude, scoped_records
from . import awards as awards_module
from .awards import Award, find_awards
from .import_bankura import parse, store_rows
from .budget import budget as compute_budget
from . import registry
from . import aiextra, insight, accounts, ai, aiadmin, analytics, chat, classify, contractors, docread, notifications, pipeline, ratelimit, worktype
from .sharing import FORMATS, MAX_BULK, PUBLIC_FIELDS, bulk_text, channels, share_text, short_date
from .registry import (CATEGORIES, DEPARTMENT_NAMES, DISTRICT_REGISTRY, HIERARCHY, SOURCES, coverage_summary, resolve_category, resolve_district)
from .catalog import ROOT, DISTRICTS, DEPARTMENTS, SOURCE, connect, decorate, decorated_rows, initialize, today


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
    wait = ratelimit.check(request)
    if wait is not None:
        return JSONResponse({'detail': 'Too many requests. Please wait a moment and try again.'}, status_code=429,
                            headers={'Retry-After': str(wait), 'Cache-Control': 'no-store'})
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers['Content-Security-Policy'] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    response.headers['Permissions-Policy'] = 'geolocation=(), camera=(), microphone=(), payment=(), usb=()'
    if request.headers.get('x-forwarded-proto', '').split(',')[-1].strip() == 'https' or os.environ.get('TENDERGURU_SECURE_COOKIE') == '1':
        response.headers['Strict-Transport-Security'] = 'max-age=31536000'  # the site is HTTPS-only behind the load balancer
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    else:
        # Pages and scripts carry no version in their URL: make browsers re-check each time (an unchanged file answers 304)
        # so nobody keeps seeing an old release after a deploy.
        response.headers['Cache-Control'] = 'no-cache'
    return response


@app.get('/workspace')
@app.get('/compare')
@app.get('/analytics')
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


@app.get('/contractors')
@app.get('/contractors/{contractor_id}')
def contractor_page(contractor_id: str | None = None):
    missing = contractor_id is not None and contractor_id not in contractors.build_profiles()
    return FileResponse(web / 'index.html', status_code=404 if missing else 200)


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
    return {'districts': DISTRICTS, 'departments': DEPARTMENTS, 'categories': [row['name'] for row in CATEGORIES],
            'source': SOURCE, 'snapshot': '2026-12-09'}


@app.get('/api/catalogue-status')
def catalogue_status():
    """Public deployment/coverage evidence; never equate indexed rows with the state total."""
    counts = {}
    for row in decorated_rows():
        counts[row['status']] = counts.get(row['status'], 0) + 1
    with connect() as db:
        snapshots = {kind: checked for kind, checked in db.execute(
            "SELECT kind,checked FROM engine_snapshots WHERE kind IN ('worker','scheduler')")}
        collection = dict(db.execute('SELECT state,COUNT(*) FROM collection_status GROUP BY state'))
        pending = db.execute('SELECT COUNT(*) FROM collection_frontier WHERE checked_at IS NULL').fetchone()[0]
    files = ['services/api/tasks.py', 'services/api/source_fetch.py', 'services/api/engine.py',
             'services/api/main.py', 'services/api/primary_portals.py', 'services/api/portal_worker.py', 'services/api/gem_connector.py', 'data/source_routes.json']
    release = hashlib.sha256()
    for name in files:
        path = ROOT / name
        if path.is_file():
            release.update(name.encode()); release.update(path.read_bytes())
    return {'indexed_notices': sum(counts.values()), 'statuses': counts,
            'indexed_active': counts.get('Open', 0) + counts.get('Upcoming', 0),
            'statewide_total': None, 'coverage_complete': False,
            'release': release.hexdigest()[:16], 'source_states': collection,
            'unvisited_pages': pending,
            'runtime': {kind: {'last_seen': snapshots.get(kind),
                              'recent': time.time() - snapshots.get(kind, 0) < 900}
                        for kind in ('worker', 'scheduler')},
            'note': 'Counts cover indexed notices only. Statewide source coverage is incomplete.'}


@app.get('/api/districts')
def districts():
    return DISTRICT_REGISTRY


@app.get('/api/portal-status')
def portal_status():
    from .primary_portals import overview
    return overview()


class PortalCapture(BaseModel):
    source_id: Literal['wb-eprocurement', 'cppp', 'gem-bidplus']
    source_url: str = Field(max_length=2000)
    html: str = Field(min_length=20, max_length=8_000_000)


@app.post('/api/admin/portal-captures')
def import_portal_capture(body: PortalCapture, request: Request):
    actor = operator(request)[0]
    from .primary_portals import parse_capture
    try:
        result = parse_capture(body.source_id, body.html.encode(), body.source_url, actor=actor)
    except (ValueError, TypeError) as error:
        raise HTTPException(422, str(error)) from None
    with connect() as db:
        aiadmin.audit(db, actor, 'portal_capture_imported', {'source': body.source_id, **result})
    return result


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


@app.get('/api/sources/coverage')
def source_coverage():
    return registry.source_coverage()


@app.get('/api/budget')
def budget_preview(official: Decimal | None = None, emd: Decimal | None = None,
                   emd_percentage: Decimal | None = None,
                   emd_kind: Literal['unknown', 'proportional', 'fixed', 'capped', 'ambiguous', 'exempt'] = 'unknown'):
    try:
        return compute_budget(official, emd, emd_percentage, emd_kind)
    except ValueError as error:
        raise HTTPException(422, str(error))


def fast_json(function):
    """Serialise a big list straight to JSON. FastAPI's generic encoder walks every value of every row and took longer
    than the search itself; the rows are already plain JSON data. `.raw` is the undecorated function, returning the list."""
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        return Response(json.dumps(function(*args, **kwargs), ensure_ascii=False, separators=(',', ':'), default=str).encode('utf-8'),
                        media_type='application/json')
    wrapper.raw = function
    return wrapper


@app.get('/api/tenders')
@fast_json
def tenders(request: Request, q: str = '', district: str = '', department: str = '', category: str = '',
            status: Literal['', 'Active tenders', 'Live corrigenda', 'Open', 'Upcoming', 'Closed', 'Cancellation notice', 'Corrigendum', 'Award notice'] = '', saved: bool = False,
            sort: Literal['closing', 'latest', 'relevance'] = 'closing',
            closes_from: date | None = None, closes_to: date | None = None,
            budget_min: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
            budget_max: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
            budget_type: Literal['', 'official', 'estimated', 'missing'] = '',
            published_within: Annotated[int | None, Query(ge=0, le=3650)] = None,
            closing_within: Annotated[int | None, Query(ge=0, le=3650)] = None,
            emd_min: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
            emd_max: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
            zero_emd: bool = False):
    """Filter tenders. district, department and category (work type, by name or slug) accept comma-separated lists;
    district aliases (e.g. Calcutta) resolve to the canonical name."""
    if ((closes_from and closes_to and closes_from > closes_to)
            or (budget_min is not None and budget_max is not None and budget_min > budget_max)
            or (emd_min is not None and emd_max is not None and emd_min > emd_max)):
        raise HTTPException(422, 'The minimum filter value must be at or below the maximum.')
    districts = {resolve_district(part) or part.strip().casefold() for part in district.split(',') if part.strip()}
    districts = {name.casefold() for name in districts}
    departments = {part.strip().casefold() for part in department.split(',') if part.strip()}
    wanted = {part.strip() for part in category.split(',') if part.strip()}
    category_slugs = {(resolve_category(name) or {'slug': name.casefold()})['slug'] for name in wanted}  # unknown names match nothing
    current = today()
    account = current_user(request) if saved else None
    if account:
        with connect() as db:
            records = db.execute('SELECT t.data FROM tenders t JOIN saved s ON t.id=s.tender_id WHERE s.user_id=?', (account[0],))
            rows = [decorate(json.loads(row[0])) for row in records]
    else:
        rows = decorated_rows()
    live_corrections = insight.live_corrigendum_ids(rows, current) if status == 'Live corrigenda' else set()
    terms = q.casefold().split()
    results = []
    for row in rows:
        if status == 'Active tenders' and row['status'] not in ('Open', 'Upcoming'):
            continue
        if status == 'Live corrigenda' and row['id'] not in live_corrections:
            continue
        if (districts and row['district'].casefold() not in districts
                or departments and row['department'].casefold() not in departments
                or category_slugs and not category_slugs.intersection(row.get('categories', []))
                or status not in ('', 'Active tenders', 'Live corrigenda') and row['status'] != status):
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
        searchable = ' '.join([row[key] for key in ('title', 'reference', 'department', 'district')] + [(row.get('work_summary') or {}).get('text', '')]).casefold()
        if all(term in searchable for term in terms):
            results.append(row)
    if sort == 'relevance' and terms:
        scores = insight.relevance(results, q)
        return sorted(results, key=lambda row: (-scores.get(row['id'], 0), row['closes'], row['id']))
    if sort == 'latest':
        return sorted(results, key=lambda row: (row['opens'], row['id']), reverse=True)
    # Closing soonest: notices still open come first (soonest deadline first), then past ones, most recently closed first.
    now = current.isoformat()
    still_open = sorted((row for row in results if row['closes'] >= now), key=lambda row: (row['closes'], row['id']))
    past = sorted((row for row in results if row['closes'] < now), key=lambda row: (row['closes'], row['id']), reverse=True)
    return still_open + past


CSV_COLUMNS = ('Reference', 'Title', 'Department', 'District', 'Status', 'Published', 'Closes', 'Budget type',
               'Budget amount (INR)', 'EMD (INR)', 'Work types', 'Official notice', 'TenderGuru page')


def csv_cell(value):
    """A spreadsheet treats a cell starting with = + - or @ as a formula; a notice title is untrusted text."""
    text = '' if value is None else str(value)
    return "'" + text if text[:1] in ('=', '+', '-', '@', '\t', '\r') else text


@app.get('/api/tenders.csv')
def tenders_csv(request: Request, q: str = '', district: str = '', department: str = '', category: str = '',
                status: Literal['', 'Active tenders', 'Live corrigenda', 'Open', 'Upcoming', 'Closed', 'Cancellation notice', 'Corrigendum', 'Award notice'] = '',
                saved: bool = False, sort: Literal['closing', 'latest', 'relevance'] = 'closing',
                closes_from: date | None = None, closes_to: date | None = None,
                budget_min: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
                budget_max: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
                budget_type: Literal['', 'official', 'estimated', 'missing'] = '',
                published_within: Annotated[int | None, Query(ge=0, le=3650)] = None,
                closing_within: Annotated[int | None, Query(ge=0, le=3650)] = None,
                emd_min: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
                emd_max: Annotated[Decimal | None, Query(ge=0, le=10**15)] = None,
                zero_emd: bool = False):
    """The same filters as /api/tenders, downloaded as a spreadsheet-ready CSV (UTF-8 with a byte order mark for Excel)."""
    rows = tenders.raw(request, q=q, district=district, department=department, category=category, status=status,
                   saved=saved, sort=sort, closes_from=closes_from, closes_to=closes_to, budget_min=budget_min,
                   budget_max=budget_max, budget_type=budget_type, published_within=published_within,
                   closing_within=closing_within, emd_min=emd_min, emd_max=emd_max, zero_emd=zero_emd)
    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(CSV_COLUMNS)
    base = str(request.base_url).rstrip('/')
    for row in rows:
        names = [(registry.category_by_slug(slug) or {}).get('name', slug) for slug in row.get('categories', [])]
        writer.writerow([csv_cell(value) for value in (
            row['reference'], row['title'], row['department'], row['district'], row['status'], row['opens'], row['closes'],
            row['budget']['label'], row['budget']['amount'], row.get('emd'), '; '.join(names),
            row.get('document'), f"{base}/tenders/{row['id']}")])
    return Response('\ufeff' + out.getvalue(), media_type='text/csv; charset=utf-8',
                    headers={'Content-Disposition': f'attachment; filename="tenderguru-{today().isoformat()}.csv"'})


@app.get('/api/tenders/{tender_id}')
def tender(tender_id: str):
    with connect() as db:
        result = db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()
        if result and db.execute('SELECT 1 FROM hidden_tenders WHERE tender_id=?', (tender_id,)).fetchone():
            result = None  # an operator took this listing down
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
    verified = False
    if account:
        with connect() as db:
            verified = accounts.is_verified(db, account[0])
    return {'email': account[1] if account else None, 'admin': bool(account and is_admin(account[0])), 'verified': verified}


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


class EmailOnly(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=254, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')]


class TokenBody(BaseModel):
    token: Annotated[str, StringConstraints(min_length=20, max_length=200)]


class ResetBody(TokenBody):
    password: Annotated[str, StringConstraints(min_length=12, max_length=128)]


def send_link(request, subject_body, token, query):
    link = f"{public_base(request)}/?{query}={token}"
    return accounts.send(subject_body[0], *subject_body[1](link))


@app.post('/api/account/password-reset')
def password_reset_request(body: EmailOnly, request: Request):
    """Always answers the same way, so the form cannot be used to find out who has an account."""
    with connect() as db:
        row = db.execute('SELECT id FROM users WHERE email=?', (body.email.casefold(),)).fetchone()
        if row:
            token = accounts.issue(db, row[0], accounts.RESET)
            send_link(request, (body.email.casefold(), accounts.reset_email), token, 'reset')
    return {'message': 'If that email has an account, a reset link has been sent. It works for one hour.'}


@app.post('/api/account/password-reset/confirm')
def password_reset_confirm(body: ResetBody):
    with connect() as db:
        account_id = accounts.redeem(db, body.token, accounts.RESET)
        if account_id is None:
            raise HTTPException(400, 'This reset link is invalid or has expired. Ask for a new one.')
        salt = secrets.token_hex(16)
        db.execute('UPDATE users SET password=? WHERE id=?', (salt + ':' + password_hash(body.password, salt), account_id))
        db.execute('DELETE FROM sessions WHERE user_id=?', (account_id,))  # anyone holding the old password is signed out
        accounts.mark_verified(db, account_id)  # the link was delivered to this mailbox
    return {'message': 'Password changed. Please sign in.'}


@app.post('/api/account/verify-email')
def verify_email_request(request: Request):
    account = user(request)
    if not account:
        raise HTTPException(401, 'Sign in first.')
    with connect() as db:
        if accounts.is_verified(db, account[0]):
            return {'verified': True, 'sent': False}
        token = accounts.issue(db, account[0], accounts.VERIFY)
    return {'verified': False, 'sent': send_link(request, (account[1], accounts.verify_email), token, 'verify')}


@app.post('/api/account/verify-email/confirm')
def verify_email_confirm(body: TokenBody):
    with connect() as db:
        account_id = accounts.redeem(db, body.token, accounts.VERIFY)
        if account_id is None:
            raise HTTPException(400, 'This confirmation link is invalid or has expired.')
        accounts.mark_verified(db, account_id)
    return {'verified': True}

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
    source_rows = [{'name': row['name'], 'url': row.get('tender_listing_url') or row.get('base_url'),
                    'method': row['connector_status'].replace('_', ' ')} for row in SOURCES]
    return {'counts': counts, 'registry': source_rows,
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


class NotifyBody(BaseModel):
    email_deadlines: bool
    days: Annotated[int, Field(ge=1, le=14)] = 3


@app.get('/api/notifications')
def notification_preferences(request: Request):
    account = current_user(request)
    with connect() as db:
        return notifications.preferences(db, account[0])


@app.put('/api/notifications')
def update_notification_preferences(body: NotifyBody, request: Request):
    account = current_user(request)
    with connect() as db:
        return notifications.set_preferences(db, account[0], body.email_deadlines, body.days)

@app.get('/api/analytics')
def analytics_summary():
    return analytics.build(decorated_rows(), today())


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
    stage: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


@app.put('/api/workspace/bids/{tender_id}')
def set_stage(request: Request, tender_id: str, body: BidStage):
    """Original stage endpoint, kept for the existing workspace page."""
    uid = current_user(request)[0]
    tender(tender_id)
    with connect() as db:
        try:
            pipeline.update_bid(db, uid, tender_id, stage=body.stage)
        except ValueError as error:
            raise HTTPException(422, str(error))
    return body


class BidUpdate(BaseModel):
    stage: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None = None
    priority: str | None = None
    internal_deadline: date | None = None
    clear_deadline: bool = False
    note: Annotated[str, StringConstraints(max_length=2000)] | None = None


@app.get('/api/pipeline')
def pipeline_board(request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        return pipeline.board(db, uid, decorate, json.loads)


@app.put('/api/pipeline/{tender_id}')
def pipeline_update(tender_id: str, body: BidUpdate, request: Request):
    uid = current_user(request)[0]
    if not body.model_fields_set:
        raise HTTPException(422, 'Provide a stage, priority, internal deadline or note.')
    tender(tender_id)
    with connect() as db:
        try:
            pipeline.update_bid(db, uid, tender_id, body.stage, body.priority, body.internal_deadline,
                                body.note, body.clear_deadline)
        except ValueError as error:
            raise HTTPException(422, str(error))
    return {'saved': True}


@app.get('/api/pipeline/{tender_id}/activity')
def pipeline_activity(tender_id: str, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        return pipeline.activity(db, uid, tender_id)


class StageName(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


@app.post('/api/pipeline/stages')
def pipeline_add_stage(body: StageName, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        try:
            return {'name': pipeline.add_stage(db, uid, body.name)}
        except ValueError as error:
            raise HTTPException(422, str(error))


@app.delete('/api/pipeline/stages/{name}')
def pipeline_remove_stage(name: str, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        try:
            if not pipeline.remove_stage(db, uid, name):
                raise HTTPException(404, 'Custom stage not found.')
        except ValueError as error:
            raise HTTPException(409, str(error))
    return {'removed': name}


@app.get('/api/calendar')
def calendar_events(request: Request, start: date | None = None, end: date | None = None):
    uid = current_user(request)[0]
    if start and end and start > end:
        raise HTTPException(422, 'Start must be on or before end.')
    with connect() as db:
        events = pipeline.calendar_events(db, uid, decorate, json.loads, start, end)
    return {'events': events, 'reminders': pipeline.reminders(events, today()),
            'notes': ['Listings carry a closing date but no closing time, so reminders are date-based.',
                      'Confirm the actual submission time in the official notice.']}


@app.get('/api/calendar.ics')
def calendar_feed(request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        events = pipeline.calendar_events(db, uid, decorate, json.loads)
    return Response(pipeline.to_ics(events), media_type='text/calendar',
                    headers={'Content-Disposition': 'attachment; filename="tenderguru-calendar.ics"'})


@app.get('/api/contractors')
def contractor_search(q: Annotated[str, Query(max_length=150)] = '', district: str = '', department: str = '',
                      category: str = '', min_awards: Annotated[int, Query(ge=1, le=1000)] = 1,
                      has_email: bool = False, has_website: bool = False, has_contact: bool = False,
                      limit: Annotated[int, Query(ge=1, le=100)] = 50):
    return contractors.find_contractors(q, district, department, category, min_awards,
                                        has_email, has_website, has_contact, limit)


@app.get('/api/contractors/compare')
def contractor_compare(ids: str):
    wanted = list(dict.fromkeys(part for part in ids.split(',') if part))
    if not 2 <= len(wanted) <= 5:
        raise HTTPException(422, 'Choose between 2 and 5 contractors to compare.')
    rows = contractors.compare(wanted)
    if rows is None:
        raise HTTPException(404, 'Contractor not found.')
    return rows


@app.get('/api/saved-contractors')
def saved_contractors(request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        ids = [row[0] for row in db.execute('SELECT contractor_id FROM saved_contractors WHERE user_id=? ORDER BY contractor_id', (uid,))]
    profiles = contractors.build_profiles()
    return [contractors.summary(profiles[cid]) for cid in ids if cid in profiles]


def load_contractor(contractor_id):
    profiles = contractors.build_profiles()
    profile = profiles.get(contractors.canonical(contractor_id, contractors.load_merges()))
    if profile is None:
        raise HTTPException(404, 'Contractor not found.')
    return profile


@app.get('/api/contractors/{contractor_id}')
def contractor_profile(contractor_id: str):
    return load_contractor(contractor_id)


@app.put('/api/saved-contractors/{contractor_id}')
def save_contractor(contractor_id: str, request: Request):
    uid = current_user(request)[0]
    load_contractor(contractor_id)
    with connect() as db:
        db.execute('INSERT OR IGNORE INTO saved_contractors VALUES (?,?)', (uid, contractor_id))
    return {'saved': True}


@app.delete('/api/saved-contractors/{contractor_id}')
def unsave_contractor(contractor_id: str, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        db.execute('DELETE FROM saved_contractors WHERE user_id=? AND contractor_id=?', (uid, contractor_id))
    return {'saved': False}


@app.get('/api/contractors/{contractor_id}/share')
def contractor_share(contractor_id: str, request: Request):
    profile = load_contractor(contractor_id)
    base = public_base(request)
    url = base + '/contractors/' + contractor_id
    lines = ['TENDERGURU | CONTRACTOR PROFILE', 'Contractor: ' + profile['name'],
             f"Published awards: {profile['award_count']}"]
    if profile['departments']:
        lines.append('Departments: ' + ', '.join(profile['departments']))
    if profile['project_districts']:
        lines.append('Project districts: ' + ', '.join(profile['project_districts']))
    lines += ['View Profile:', url, 'Shared via TenderGuru']
    text = '\n'.join(lines)
    return {'text': text, 'url': url, 'channels': channels(text, url, 'TenderGuru contractor profile')}


class CorrectionRequest(BaseModel):
    kind: Literal['correction', 'removal']
    field: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=1000)]


@app.post('/api/contractors/{contractor_id}/corrections')
def contractor_correction(contractor_id: str, body: CorrectionRequest, request: Request):
    uid = current_user(request)[0]
    load_contractor(contractor_id)
    with connect() as db:
        open_count = db.execute("SELECT COUNT(*) FROM contractor_corrections WHERE user_id=? AND status='open'", (uid,)).fetchone()[0]
        if open_count >= 10:
            raise HTTPException(429, 'You have 10 open requests. Wait for review before sending more.')
        db.execute('INSERT INTO contractor_corrections (user_id,contractor_id,kind,field,message,created_at) VALUES (?,?,?,?,?,?)',
                   (uid, contractor_id, body.kind, body.field, body.message,
                    datetime.now(timezone.utc).isoformat(timespec='seconds')))
    return {'received': True}


class CredentialsBody(BaseModel):
    turnover_inr: str | None = Field(None, max_length=20)
    similar_work_inr: str | None = Field(None, max_length=20)
    registrations: list[Annotated[str, StringConstraints(max_length=80)]] = Field(default_factory=list, max_length=30)
    certifications: list[Annotated[str, StringConstraints(max_length=80)]] = Field(default_factory=list, max_length=30)


Money = Annotated[str, StringConstraints(pattern=r'^\d{1,6}(\.\d{1,2})?$')]
FeatureName = Literal['tender_analysis', 'chat', 'document_reading']


class AISettingsBody(BaseModel):
    enabled: bool | None = None
    daily_usd_limit: Money | None = None
    monthly_usd_limit: Money | None = None
    daily_token_limit: int | None = Field(None, ge=0, le=1_000_000_000)
    user_daily_calls: int | None = Field(None, ge=0, le=1000)
    features: dict[FeatureName, bool] | None = None
    auto_read: bool | None = None
    feature_daily_calls: dict[FeatureName, Annotated[int, Field(ge=0, le=100_000)]] | None = None
    model: Annotated[str, StringConstraints(pattern=r'^[a-z0-9.-]{3,60}$')] | None = None


class KeyBody(BaseModel):
    key: Annotated[str, StringConstraints(max_length=400)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    expected_version: int = Field(ge=0)


class RevokeBody(BaseModel):
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    expected_version: int = Field(ge=1)


class TestBody(BaseModel):
    model: Annotated[str, StringConstraints(pattern=r'^[a-z0-9.-]{3,60}$')] | None = None


def reauthenticate(account_id, password):
    """Operators confirm their password again before any key change. Repeated failures lock the action for ten minutes."""
    try:
        with connect() as db:
            aiadmin.check_reauth_allowed(db, account_id)
            row = db.execute('SELECT password FROM users WHERE id=?', (account_id,)).fetchone()
            salt, expected = row[0].split(':')
            good = hmac.compare_digest(password_hash(password, salt), expected)
            if not good:
                aiadmin.audit(db, account_id, 'reauth_failed', {})
    except ai.AIError as error:
        ai_failure(error)
    if not good:
        raise HTTPException(403, 'Password is incorrect.')


def ai_admin_state():
    aiadmin.reconcile()
    return ai.usage_summary() | {'configured': ai.configured(), 'models': sorted(ai.PRICES), 'keys': aiadmin.key_status()}


class AnalysisRequest(BaseModel):
    refresh: bool = False


def ai_failure(error):
    raise HTTPException(error.status, error.message)


class ChatMessage(BaseModel):
    role: Literal['user', 'assistant']
    content: Annotated[str, StringConstraints(max_length=4000)]


class ChatBody(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)


@app.post('/api/chat')
def chat_turn(body: ChatBody, request: Request):
    uid = current_user(request)[0]
    try:
        return chat.converse([m.model_dump() for m in body.messages], uid)
    except ai.AIError as error:
        ai_failure(error)


@app.get('/api/ai/status')
def ai_status():
    with connect() as db:
        enabled = ai.settings(db)['enabled']
    return {'enabled': enabled, 'configured': ai.configured(), 'available': enabled and ai.configured(),
            'note': 'AI analysis is optional. Listings, filters, sharing and pipeline work without it.'}


@app.get('/api/company-credentials')
def read_credentials(request: Request):
    return ai.get_credentials(current_user(request)[0])


@app.put('/api/company-credentials')
def write_credentials(body: CredentialsBody, request: Request):
    try:
        return ai.save_credentials(current_user(request)[0], body.turnover_inr, body.similar_work_inr,
                                   body.registrations, body.certifications)
    except ai.AIError as error:
        ai_failure(error)


@app.get('/api/tenders/{tender_id}/ai-analysis')
def read_analysis(tender_id: str, request: Request):
    """Stored analysis only. Never calls Claude, never spends."""
    current_user(request)
    load_tender(tender_id)
    found = ai.cached_analysis(tender_id)
    if not found:
        raise HTTPException(404, 'No AI analysis exists for this tender yet.')
    return found | {'cached': True}


@app.post('/api/tenders/{tender_id}/ai-analysis')
def run_analysis(tender_id: str, request: Request, body: AnalysisRequest = AnalysisRequest()):
    uid = current_user(request)[0]
    record = load_tender(tender_id)
    try:
        return ai.analyze_tender(record, uid, refresh=body.refresh)
    except ai.AIError as error:
        ai_failure(error)


@app.get('/api/tenders/{tender_id}/eligibility')
def tender_eligibility(tender_id: str, request: Request):
    uid = current_user(request)[0]
    load_tender(tender_id)
    found = ai.cached_analysis(tender_id)
    if not found:
        raise HTTPException(409, 'Run the AI analysis for this tender first.')
    return ai.check_eligibility(found, ai.get_credentials(uid)) | {'doc_hash': found['doc_hash']}


@app.get('/api/tenders/{tender_id}/risks')
def tender_risks(tender_id: str):
    record = load_tender(tender_id)
    found = ai.cached_analysis(tender_id)
    return {'analysed': bool(found), 'flags': ai.risk_flags(record, found),
            'note': None if found else 'Document-based risks appear after the AI analysis is run.'}


@app.get('/api/admin/ai')
def admin_ai(request: Request):
    operator(request)
    return ai_admin_state()


@app.put('/api/admin/ai')
def admin_ai_settings(body: AISettingsBody, request: Request):
    uid = operator(request)[0]
    if body.model is not None and body.model not in ai.PRICES:
        raise HTTPException(422, 'Choose one of the supported models: ' + ', '.join(sorted(ai.PRICES)))
    before = ai.usage_summary()
    try:
        with connect() as db:
            ai.update_settings(db, body.enabled, body.daily_usd_limit, body.user_daily_calls, body.monthly_usd_limit,
                               body.daily_token_limit, body.features, body.feature_daily_calls, body.model, body.auto_read)
    except ai.AIError as error:
        ai_failure(error)
    after = ai.usage_summary()
    changed = {key: {'from': before[key], 'to': after[key]} for key in
               ('enabled', 'model', 'daily_usd_limit', 'monthly_usd_limit', 'daily_token_limit', 'user_daily_calls',
                'features', 'feature_daily_calls', 'auto_read') if before[key] != after[key]}
    if changed:
        with connect() as db:
            aiadmin.audit(db, uid, 'settings_changed', changed)
    return ai_admin_state()


@app.post('/api/admin/ai/test')
def admin_ai_test(request: Request, body: TestBody = TestBody()):
    """Send one tiny real request with every configured key, so the operator sees which keys work."""
    uid = operator(request)[0]
    model = body.model or ai.model_name()
    if model not in ai.PRICES:
        raise HTTPException(422, 'Choose one of the supported models: ' + ', '.join(sorted(ai.PRICES)))
    creds = aiadmin.credentials()
    if not creds:
        raise HTTPException(503, 'No Claude key is configured.')
    results = []
    for cred in creds:
        try:
            results.append({'source': cred['source']} | aiadmin.run_live_test(uid, cred['key'], model))
        except ai.AIError as error:
            results.append({'source': cred['source'], 'ok': False, 'error': error.message})
    with connect() as db:
        aiadmin.audit(db, uid, 'keys_tested', {'model': model, 'results': [[r['source'], r['ok']] for r in results]})
    return {'model': model, 'results': results}


@app.put('/api/admin/ai/keys/{role}')
def admin_ai_key(role: Literal['primary', 'fallback'], body: KeyBody, request: Request):
    """Replace a key: password again, live check against Anthropic, then an atomic versioned swap."""
    uid = operator(request)[0]
    reauthenticate(uid, body.password)
    try:
        key = aiadmin.clean_key(body.key)
        if not aiadmin.can_store_keys():
            raise aiadmin.AdminError('Storing keys in the app needs TENDERGURU_MASTER_KEY to be set by the operator. '
                                     'Until then, use the environment or Secrets Manager.')
        proof = aiadmin.run_live_test(uid, key, ai.model_name())
        aiadmin.store_key(uid, role, key, body.expected_version, ai.now())
    except ai.AIError as error:
        ai_failure(error)
    return ai_admin_state() | {'verified': proof}


@app.post('/api/admin/ai/keys/{role}/revoke')
def admin_ai_key_revoke(role: Literal['primary', 'fallback'], body: RevokeBody, request: Request):
    uid = operator(request)[0]
    reauthenticate(uid, body.password)
    try:
        aiadmin.revoke_key(uid, role, body.expected_version)
    except ai.AIError as error:
        ai_failure(error)
    return ai_admin_state()


@app.get('/api/admin/ai/usage')
def admin_ai_usage(request: Request, group: Literal['model', 'feature', 'user', 'day'] = 'feature',
                   month: Annotated[str, StringConstraints(pattern=r'^\d{4}-\d{2}$')] | None = None):
    operator(request)
    return aiadmin.usage_report(group, month)


class DepartmentBody(BaseModel):
    department: Annotated[str, StringConstraints(min_length=2, max_length=150)]


@app.get('/api/admin/classification')
def admin_classification(request: Request, limit: Annotated[int, Query(ge=1, le=200)] = 50):
    """Counts by how each tender got its department, plus the unclassified tenders an operator should label."""
    operator(request)
    with connect() as db:
        summary = classify.summary(db)
        review = []
        for (data,) in db.execute('SELECT data FROM tenders ORDER BY id'):
            row = json.loads(data)
            if row.get('department') in (None, '', 'Unclassified'):
                review.append({'id': row['id'], 'title': row['title'], 'district': row['district'], 'closes': row['closes'],
                               'description': (row.get('reference') or '')[:300], 'candidates': classify.candidates(row)})
                if len(review) >= limit:
                    break
    return {'summary': summary, 'rules_version': classify.VERSION, 'departments': DEPARTMENT_NAMES, 'review': review}


@app.post('/api/admin/classification/rerun')
def admin_classification_rerun(request: Request):
    uid = operator(request)[0]
    with connect() as db:
        result = classify.reclassify_all(db) | {'work_types': worktype.reclassify_all(db)}
        aiadmin.audit(db, uid, 'classification_rerun', result)
    return result


@app.put('/api/admin/tenders/{tender_id}/department')
def admin_set_department(tender_id: Annotated[str, Path(max_length=80)], body: DepartmentBody, request: Request):
    """An operator's choice is final: the rules never overwrite it."""
    uid = operator(request)[0]
    if body.department not in DEPARTMENT_NAMES:
        raise HTTPException(422, 'Choose one of the registered departments.')
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        found = db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()
        if not found:
            raise HTTPException(404, 'Tender not found.')
        row = json.loads(found[0])
        before = row.get('department')
        row['department'] = body.department
        row['department_basis'] = {'method': 'operator', 'by': uid, 'at': ai.now()}
        db.execute('UPDATE tenders SET data=? WHERE id=?', (json.dumps(row), tender_id))
        aiadmin.audit(db, uid, 'department_set', {'tender': tender_id, 'from': before, 'to': body.department})
    return {'id': tender_id, 'department': body.department, 'department_basis': row['department_basis']}


class WorkTypeBody(BaseModel):
    category: Annotated[str, StringConstraints(min_length=2, max_length=80)]


@app.get('/api/admin/work-types')
def admin_work_types(request: Request, limit: Annotated[int, Query(ge=1, le=200)] = 50):
    """How tenders got their work type, plus unlabelled tenders an operator can label."""
    operator(request)
    with connect() as db:
        summary = worktype.summary(db)
        review = []
        for (data,) in db.execute('SELECT data FROM tenders ORDER BY id'):
            row = json.loads(data)
            if row.get('category') in (None, '', 'Unclassified'):
                review.append({'id': row['id'], 'title': row['title'], 'district': row['district'], 'closes': row['closes'],
                               'department': row['department'], 'description': (row.get('reference') or '')[:300]})
                if len(review) >= limit:
                    break
    return {'summary': summary, 'rules_version': worktype.VERSION, 'categories': [{'slug': r['slug'], 'name': r['name']} for r in CATEGORIES],
            'review': review}


@app.put('/api/admin/tenders/{tender_id}/work-type')
def admin_set_work_type(tender_id: Annotated[str, Path(max_length=80)], body: WorkTypeBody, request: Request):
    """An operator's choice is final: the rules never overwrite it."""
    uid = operator(request)[0]
    chosen = resolve_category(body.category)
    if not chosen:
        raise HTTPException(422, 'Choose one of the registered work categories.')
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        found = db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()
        if not found:
            raise HTTPException(404, 'Tender not found.')
        row = json.loads(found[0])
        before = row.get('category')
        row['category'], row['categories'] = chosen['name'], [chosen['slug']]
        row['category_basis'] = {'method': 'operator', 'by': uid, 'at': ai.now()}
        db.execute('UPDATE tenders SET data=? WHERE id=?', (json.dumps(row), tender_id))
        aiadmin.audit(db, uid, 'work_type_set', {'tender': tender_id, 'from': before, 'to': chosen['name']})
    return {'id': tender_id, 'category': chosen['name'], 'categories': row['categories'], 'category_basis': row['category_basis']}


class AwardNoticeBody(BaseModel):
    contractor: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=240)]
    department: Annotated[str, StringConstraints(max_length=150)]
    category: Annotated[str, StringConstraints(max_length=100)]
    amount: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=2)
    awarded: date | None = None


def _award_notices(db, limit=200):
    awards = {award['id']: award for (data,) in db.execute('SELECT data FROM awards') for award in [json.loads(data)]}
    rows = []
    for (data,) in db.execute('SELECT data FROM tenders ORDER BY id'):
        row = json.loads(data)
        if row.get('notice_type') == 'Award notice':
            rows.append({'id': row['id'], 'title': row['title'], 'district': row['district'], 'reference': row.get('reference'),
                         'published': row['opens'], 'document': row['document'], 'department': row['department'],
                         'category': row.get('category'), 'award': awards.get(awards_module.NOTICE_PREFIX + row['id'])})
    rows.sort(key=lambda r: r['published'], reverse=True)
    rows.sort(key=lambda r: r['award'] is not None)  # notices still waiting for an operator come first, newest first
    return rows[:limit]


@app.get('/api/admin/award-notices')
def admin_award_notices(request: Request):
    """Official award notices found in the district listings, and the awards operators recorded from them."""
    operator(request)
    with connect() as db:
        rows = _award_notices(db)
    return {'notices': rows, 'recorded': sum(1 for r in rows if r['award']),
            'departments': DEPARTMENT_NAMES, 'categories': [{'slug': r['slug'], 'name': r['name']} for r in CATEGORIES]}


@app.put('/api/admin/award-notices/{tender_id}')
def admin_record_award(tender_id: Annotated[str, Path(max_length=80)], body: AwardNoticeBody, request: Request):
    """Record what an award notice says. The award's source is the notice PDF, so anyone can check it."""
    uid = operator(request)[0]
    if body.department not in DEPARTMENT_NAMES:
        raise HTTPException(422, 'Choose one of the registered departments.')
    chosen = resolve_category(body.category)
    if not chosen:
        raise HTTPException(422, 'Choose one of the registered work categories.')
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        found = db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()
        if not found:
            raise HTTPException(404, 'Notice not found.')
        try:
            award = awards_module.award_from_notice(json.loads(found[0]), body.contractor, body.department, chosen['name'], body.amount, body.awarded)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        existed = db.execute('SELECT 1 FROM awards WHERE id=?', (award.id,)).fetchone() is not None
        db.execute('INSERT INTO awards VALUES (?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data', (award.id, award.model_dump_json()))
        aiadmin.audit(db, uid, 'award_recorded', {'notice': tender_id, 'contractor': award.contractor, 'updated': existed})
    return json.loads(award.model_dump_json())


@app.delete('/api/admin/award-notices/{tender_id}')
def admin_remove_award(tender_id: Annotated[str, Path(max_length=80)], request: Request):
    """Remove an award recorded by mistake (only awards created from notices, never imported ones)."""
    uid = operator(request)[0]
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        removed = db.execute('DELETE FROM awards WHERE id=?', (awards_module.NOTICE_PREFIX + tender_id,)).rowcount
        if not removed:
            raise HTTPException(404, 'No award was recorded from this notice.')
        aiadmin.audit(db, uid, 'award_removed', {'notice': tender_id})
    return {'removed': True}


class ReadBody(BaseModel):
    limit: int = Field(5, ge=1, le=10)


@app.get('/api/admin/document-reading')
def admin_document_reading(request: Request):
    """Price a reading pass (nothing is spent) and show how earlier passes went."""
    operator(request)
    return docread.estimate() | {'auto_read': ai.usage_summary()['auto_read'], 'configured': ai.configured()}


@app.post('/api/admin/document-reading')
def admin_read_documents(body: ReadBody, request: Request):
    """Read a few official PDFs now (up to 10 per request; the sync job and CLI do larger batches). This spends money."""
    uid = operator(request)[0]
    if not ai.configured():
        raise HTTPException(503, 'No Claude key is configured.')
    summary = docread.run(body.limit, uid)
    with connect() as db:
        aiadmin.audit(db, uid, 'documents_read', {key: summary[key] for key in ('considered', 'read', 'work_types_set', 'departments_set', 'stopped')})
    return summary


@app.get('/api/admin/audit')
def admin_audit_log(request: Request):
    operator(request)
    return aiadmin.read_audit()


@app.get('/api/admin/corrections')
def admin_corrections(request: Request):
    operator(request)
    with connect() as db:
        rows = db.execute('SELECT id,contractor_id,kind,field,message,status,created_at FROM contractor_corrections ORDER BY id DESC LIMIT 200').fetchall()
    keys = ('id', 'contractor_id', 'kind', 'field', 'message', 'status', 'created_at')
    return [dict(zip(keys, row)) for row in rows]


@app.get('/api/admin/contractor-duplicates')
def admin_duplicates(request: Request):
    operator(request)
    return contractors.possible_duplicates(contractors.build_profiles())


# ---- Stage 16: operator tools, teams, document vault ----

import threading
from urllib.parse import quote

from . import manage, teams, vault
from .district_sources import SOURCES as SYNC_SOURCES, sync as sync_district


@app.exception_handler(teams.TeamError)
@app.exception_handler(vault.VaultError)
@app.exception_handler(manage.ManageError)
async def domain_error(request: Request, error):
    return JSONResponse({'detail': error.message}, status_code=error.status)


class OperatorFlag(BaseModel):
    operator: bool


class HideBody(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class MergeBody(BaseModel):
    alias: Annotated[str, StringConstraints(min_length=3, max_length=100)]
    target: Annotated[str, StringConstraints(min_length=3, max_length=100)]


@app.get('/api/admin/users')
def admin_users(request: Request):
    operator(request)
    with connect() as db:
        return manage.users_overview(db)


@app.put('/api/admin/users/{user_id}/operator')
def admin_set_operator(user_id: int, body: OperatorFlag, request: Request):
    actor = operator(request)[0]
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        result = manage.set_operator(db, actor, user_id, body.operator)
        aiadmin.audit(db, actor, 'operator_granted' if body.operator else 'operator_revoked', {'user': user_id})
    return result


@app.post('/api/admin/users/{user_id}/sign-out')
def admin_sign_out(user_id: int, request: Request):
    actor = operator(request)[0]
    with connect() as db:
        result = manage.sign_out_everywhere(db, user_id)
        aiadmin.audit(db, actor, 'user_signed_out', {'user': user_id})
    return result


@app.get('/api/admin/hidden-tenders')
def admin_hidden(request: Request):
    operator(request)
    with connect() as db:
        return manage.hidden_list(db)


@app.put('/api/admin/tenders/{tender_id}/hidden')
def admin_hide(tender_id: Annotated[str, Path(max_length=80)], body: HideBody, request: Request):
    actor = operator(request)[0]
    with connect() as db:
        result = manage.hide_tender(db, actor, tender_id, body.reason)
        aiadmin.audit(db, actor, 'tender_hidden', {'tender': tender_id, 'reason': body.reason})
    return result


@app.delete('/api/admin/tenders/{tender_id}/hidden')
def admin_unhide(tender_id: Annotated[str, Path(max_length=80)], request: Request):
    actor = operator(request)[0]
    with connect() as db:
        result = manage.unhide_tender(db, tender_id)
        aiadmin.audit(db, actor, 'tender_unhidden', {'tender': tender_id})
    return result


_sync_lock = threading.Lock()


@app.get('/api/admin/source-jobs')
def admin_source_jobs(request: Request):
    operator(request)
    with connect() as db:
        return {'districts': manage.source_jobs(db, sorted(SYNC_SOURCES)), 'running': _sync_lock.locked()}


@app.get('/api/admin/source-collection')
def admin_source_collection(request: Request):
    operator(request)
    from .source_fetch import overview
    with connect() as db:
        return overview(db)


@app.get('/api/admin/extraction-engine')
def extraction_engine(request: Request):
    operator(request)
    from .engine import overview
    return overview()


@app.post('/api/admin/extraction-engine/{source_id}/retry', status_code=202)
def engine_retry(source_id: str, request: Request):
    actor = operator(request)[0]
    from .engine import request_retry
    try:
        job = request_retry(source_id, actor)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    with connect() as db:
        aiadmin.audit(db, actor, 'source_retry_queued', {'source': source_id, 'job': job})
    return {'queued': job}


class ConnectorProfile(BaseModel):
    mode: Literal['http', 'auto', 'playwright', 'seleniumbase']
    actions: list[dict] = Field(default_factory=list, max_length=10)


@app.put('/api/admin/extraction-engine/{source_id}/connector')
def engine_connector(source_id: str, body: ConnectorProfile, request: Request):
    actor = operator(request)[0]
    from . import engine, browser_capture
    try:
        engine.source(source_id)
        profile = browser_capture.validate_profile(body.model_dump())
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    with connect() as db:
        db.execute('INSERT OR REPLACE INTO engine_connectors VALUES (?,?,?,?)', (source_id, json.dumps(profile), actor, time.time()))
        aiadmin.audit(db, actor, 'connector_configured', {'source': source_id, 'mode': profile['mode']})
    return profile


@app.get('/api/tenders/{tender_id}/stored-documents')
def stored_tender_documents(tender_id: str):
    with connect() as db:
        row = db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()
        if not row:
            raise HTTPException(404, 'Tender not found')
        tender = json.loads(row[0])
        output = []
        for url in tender.get('documents', [tender['document']]):
            stored = db.execute('SELECT id,hash,size,text_state,checked_at FROM stored_documents WHERE url=? ORDER BY checked_at DESC LIMIT 1', (url,)).fetchone()
            if stored:
                output.append(dict(zip(('id','hash','size','text_state','checked_at'), stored)))
    return output


@app.get('/api/stored-documents/{identifier}')
def stored_document_download(identifier: Annotated[str, Path(pattern=r'^[a-f0-9]{64}$')]):
    from .documents import download
    try:
        kind, location = download(identifier)
    except FileNotFoundError as error:
        raise HTTPException(404, str(error)) from None
    if kind == 'redirect':
        return RedirectResponse(location, headers={'Cache-Control': 'private, no-store', 'Referrer-Policy': 'no-referrer'})
    return FileResponse(location, filename='tender' + location.suffix, headers={'X-Content-Type-Options': 'nosniff'})


@app.get('/api/admin/source-intake')
def admin_source_intake(request: Request, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    operator(request)
    with connect() as db:
        cursor = db.execute('SELECT * FROM collection_intake WHERE state<>? ORDER BY last_seen DESC,id LIMIT ? OFFSET ?',
                            ('imported', limit, offset))
        records = [dict(zip([col[0] for col in cursor.description], row)) for row in cursor]
        count = db.execute('SELECT COUNT(*) FROM collection_intake WHERE state<>?', ('imported',)).fetchone()[0]
        for item in records:
            stored = db.execute('SELECT id FROM stored_documents WHERE url=? ORDER BY checked_at DESC LIMIT 1', (item['document_url'],)).fetchone()
            item['stored_document_id'] = stored[0] if stored else None
    return {'records': records, 'total': count, 'next_offset': offset + limit if offset + limit < count else None}


@app.post('/api/admin/source-jobs/{district}/run', status_code=202)
def admin_run_source(district: Annotated[str, Path(max_length=60)], request: Request):
    """Start one district's sync in the background. Only one runs at a time."""
    actor = operator(request)[0]
    if district not in SYNC_SOURCES:
        raise HTTPException(404, 'Unknown district source.')
    if not _sync_lock.acquire(blocking=False):
        raise HTTPException(409, 'A sync is already running. Wait for it to finish.')

    def work():
        try:
            sync_district(district)
        finally:
            _sync_lock.release()

    with connect() as db:
        aiadmin.audit(db, actor, 'source_sync_started', {'district': district})
    threading.Thread(target=work, daemon=True).start()
    return {'started': district}


@app.get('/api/admin/contractor-merges')
def admin_merges(request: Request):
    operator(request)
    with connect() as db:
        return contractors.list_merges(db)


@app.post('/api/admin/contractor-merges')
def admin_merge(body: MergeBody, request: Request):
    actor = operator(request)[0]
    known = set(contractors.build_profiles())
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        try:
            result = contractors.merge(db, actor, body.alias, body.target, known | set(contractors.load_merges()))
        except ValueError as error:
            raise HTTPException(422, str(error))
        aiadmin.audit(db, actor, 'contractors_merged', result)
    return result


@app.delete('/api/admin/contractor-merges/{alias}')
def admin_unmerge(alias: Annotated[str, Path(max_length=100)], request: Request):
    actor = operator(request)[0]
    with connect() as db:
        try:
            result = contractors.unmerge(db, alias)
        except ValueError as error:
            raise HTTPException(404, str(error))
        aiadmin.audit(db, actor, 'contractors_unmerged', result)
    return result


# ---- teams ----

class TeamName(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]


class InviteBody(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=254, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')]
    role: Literal['editor', 'viewer'] = 'viewer'


class RoleBody(BaseModel):
    role: Literal['owner', 'editor', 'viewer']


class ShareBody(BaseModel):
    tender_id: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    note: Annotated[str, StringConstraints(max_length=500)] = ''


@app.get('/api/teams')
def my_teams(request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        return teams.mine(db, uid)


@app.post('/api/teams')
def create_team(body: TeamName, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        return teams.create(db, uid, body.name)


@app.delete('/api/teams/{team_id}')
def delete_team(team_id: int, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        return teams.delete_team(db, team_id, uid)


@app.get('/api/teams/{team_id}/members')
def team_members(team_id: int, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        return teams.members(db, team_id, uid)


@app.post('/api/teams/{team_id}/members')
def team_invite(team_id: int, body: InviteBody, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        return teams.invite(db, team_id, uid, body.email, body.role)


@app.put('/api/teams/{team_id}/members/{member_id}')
def team_set_role(team_id: int, member_id: int, body: RoleBody, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        return teams.set_role(db, team_id, uid, member_id, body.role)


@app.delete('/api/teams/{team_id}/members/{member_id}')
def team_remove_member(team_id: int, member_id: int, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        return teams.remove_member(db, team_id, uid, member_id)


@app.get('/api/teams/{team_id}/tenders')
def team_tenders(team_id: int, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        rows = teams.shared_tenders(db, team_id, uid)
    return [{'tender': decorate(json.loads(data)), 'note': note, 'added_by': email, 'added_at': at} for data, note, email, at in rows]


@app.put('/api/teams/{team_id}/tenders')
def team_share_tender(team_id: int, body: ShareBody, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        return teams.share_tender(db, team_id, uid, body.tender_id, body.note)


@app.delete('/api/teams/{team_id}/tenders/{tender_id}')
def team_unshare_tender(team_id: int, tender_id: Annotated[str, Path(max_length=80)], request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        return teams.unshare_tender(db, team_id, uid, tender_id)


# ---- private document vault ----

@app.get('/api/vault')
def vault_list(request: Request, tender_id: Annotated[str, Query(max_length=80)] = ''):
    uid = current_user(request)[0]
    with connect() as db:
        return vault.listing(db, uid, tender_id or None)


@app.get('/api/vault/search')
def vault_search(request: Request, q: Annotated[str, Query(max_length=200)], tender_id: Annotated[str, Query(max_length=80)] = ''):
    uid = current_user(request)[0]
    with connect() as db:
        return vault.search(db, uid, q, tender_id or None)


@app.put('/api/vault')
async def vault_upload(request: Request, name: Annotated[str, Query(min_length=1, max_length=200)],
                       tender_id: Annotated[str, Query(max_length=80)] = ''):
    """Upload the file as the raw request body (not a form), with its name in the query string."""
    uid = current_user(request)[0]
    declared = request.headers.get('content-length')
    if declared and declared.isdigit() and int(declared) > vault.MAX_BYTES:
        raise vault.VaultError(413, f'Files can be up to {vault.MAX_BYTES // (1024 * 1024)} MB.')
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > vault.MAX_BYTES:
            raise vault.VaultError(413, f'Files can be up to {vault.MAX_BYTES // (1024 * 1024)} MB.')
    with connect() as db:
        return vault.add(db, uid, name, bytes(data), tender_id or None)


@app.get('/api/vault/{doc_id}/file')
def vault_download(doc_id: int, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        name, mime, data = vault.fetch(db, uid, doc_id)
    return Response(data, media_type=mime, headers={
        'Content-Disposition': "attachment; filename*=UTF-8''" + quote(name), 'Cache-Control': 'private, no-store'})


@app.delete('/api/vault/{doc_id}')
def vault_delete(doc_id: int, request: Request):
    uid = current_user(request)[0]
    with connect() as db:
        return vault.remove(db, uid, doc_id)


@app.get('/api/admin/tender-duplicates')
def admin_tender_duplicates(request: Request):
    operator(request)
    with connect() as db:
        return manage.duplicate_groups(db)


@app.get('/api/admin/tenders/{tender_id}/versions')
def admin_tender_versions(tender_id: Annotated[str, Path(max_length=80)], request: Request):
    operator(request)
    with connect() as db:
        return manage.versions(db, tender_id)


# ---- comparison, similar tenders, change history ----

@app.get('/api/compare')
def compare_tenders(ids: Annotated[str, Query(max_length=400)]):
    wanted = list(dict.fromkeys(part.strip() for part in ids.split(',') if part.strip()))
    if not 2 <= len(wanted) <= 4:
        raise HTTPException(422, 'Choose between 2 and 4 tenders to compare.')
    return insight.compare([tender(tender_id) for tender_id in wanted], today())


@app.get('/api/tenders/{tender_id}/similar')
def similar_tenders(tender_id: Annotated[str, Path(max_length=80)]):
    return insight.similar(tender(tender_id), decorated_rows(), today())


@app.get('/api/tenders/{tender_id}/changes')
def tender_changes(tender_id: Annotated[str, Path(max_length=80)]):
    tender(tender_id)
    with connect() as db:
        return insight.public_changes(db, tender_id)


# ---- BOQ analysis and corrigendum reading (AI; need a configured key) ----

def _ai_boq_tender(tender_id):
    record = load_tender(tender_id)
    if record.get('notice_type') in ('Corrigendum', 'Cancellation notice', 'Award notice'):
        raise HTTPException(422, 'A bill of quantities is read from the tender notice itself, not from a corrigendum, cancellation or award notice.')
    return record


@app.get('/api/tenders/{tender_id}/corrigenda')
def tender_corrigenda(tender_id: Annotated[str, Path(max_length=80)]):
    return insight.corrigenda(tender(tender_id), decorated_rows())


@app.get('/api/tenders/{tender_id}/boq')
def read_boq(tender_id: Annotated[str, Path(max_length=80)], request: Request):
    """Stored BOQ analysis only. Never calls Claude, never spends."""
    current_user(request)
    _ai_boq_tender(tender_id)
    found = aiextra.cached_boq(tender_id)
    if not found:
        raise HTTPException(404, 'No BOQ analysis exists for this tender yet.')
    return found | {'cached': True}


@app.post('/api/tenders/{tender_id}/boq')
def run_boq(tender_id: Annotated[str, Path(max_length=80)], request: Request, body: AnalysisRequest = AnalysisRequest()):
    uid = current_user(request)[0]
    record = _ai_boq_tender(tender_id)
    try:
        return aiextra.analyze_boq(record, uid, refresh=body.refresh)
    except ai.AIError as error:
        ai_failure(error)


@app.get('/api/tenders/{tender_id}/corrigendum-reading')
def read_corrigendum_result(tender_id: Annotated[str, Path(max_length=80)], request: Request):
    current_user(request)
    if load_tender(tender_id).get('notice_type') != 'Corrigendum':
        raise HTTPException(422, 'This is not a corrigendum notice.')
    found = aiextra.cached_corrigendum(tender_id)
    if not found:
        raise HTTPException(404, 'This corrigendum has not been read yet.')
    return found | {'cached': True}


@app.post('/api/tenders/{tender_id}/corrigendum-reading')
def run_corrigendum_reading(tender_id: Annotated[str, Path(max_length=80)], request: Request, body: AnalysisRequest = AnalysisRequest()):
    uid = current_user(request)[0]
    record = load_tender(tender_id)
    if record.get('notice_type') != 'Corrigendum':
        raise HTTPException(422, 'This is not a corrigendum notice.')
    try:
        return aiextra.read_corrigendum(record, uid, refresh=body.refresh)
    except ai.AIError as error:
        ai_failure(error)
