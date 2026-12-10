"""Bounded, resumable discovery and collection from registered public sources.

Run with --probe to check access only, or without it to discover tender pages and
documents. Unknown locations/dates are retained in intake, never invented.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import hashlib
from http.cookiejar import CookieJar
import ipaddress
import json
import re
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPCookieProcessor, HTTPSHandler, Request, build_opener, getproxies
from urllib.robotparser import RobotFileParser

from lxml import etree, html

from . import catalog, registry, source_tls
from .import_bankura import NoRows, parse, store_rows
from .source_access import BLOCKED_MESSAGE, requires_human_verification

AGENT = 'TenderGuru/1.0'
MAX_BYTES = 2_000_000
MAX_PAGES = 12
MAX_LINKS = 100
PROCUREMENT = re.compile(r'\btenders?\b|\bquotations?\b|\bcorrigend\w*\b|\bprocurement\b|\bni[etq]\b|\brfp\b|\beoi\b|\bbid\s+(?:notice|invitation)', re.I)
PAGE_LINK = re.compile(r'tender|quotation|procurement|corrigend|contract|eoi|rfp|auction|next|archive', re.I)
DOC_HOSTS = {'cdn.s3waas.gov.in', 'cdnbbsr.s3waas.gov.in'}
DATE = re.compile(r'\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/.-]\d{1,2}[/.-]\d{4}|\d{1,2}\s+[A-Za-z]+\s+\d{4})\b')
HEADERS = {
    'title': {'title', 'tender title', 'name of work', 'description', 'subject', 'tender description'},
    'opens': {'start date', 'publish date', 'published date', 'publication date', 'issue date', 'upload date', 'date of publication'},
    'closes': {'end date', 'closing date', 'last date', 'bid submission end date', 'submission deadline', 'last date of submission'},
    'reference': {'tender no', 'tender number', 'reference', 'reference no', 'nit no', 'tender id'},
}


@lru_cache(maxsize=1)
def document_hosts():
    hosts = set(DOC_HOSTS)
    for source in registry.SOURCES:
        if source.get('source_group') in ('Local government directories', 'Supporting and discovery references'):
            continue
        for seed in seeds(source):
            host = urlsplit(seed).hostname
            if host:
                hosts.update((host, host.removeprefix('www.'), 'www.' + host.removeprefix('www.')))
    return hosts


def parse_date(text):
    match = DATE.search(text)
    if match:
        for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y', '%d %b %Y', '%d %B %Y'):
            try:
                return datetime.strptime(match[0], fmt).date().isoformat()
            except ValueError:
                pass
    return None


def structured_rows(content, current, source):
    """Only publish rows whose title, both dates, district and PDF are evidenced."""
    tree = html.fromstring(content)
    rows = []
    host = urlsplit(current).hostname
    hosts = {host, host.removeprefix('www.'), 'www.' + host.removeprefix('www.')} | DOC_HOSTS
    for table in tree.xpath('//table'):
        heading = next((row for row in table.xpath('./tr | ./thead/tr | ./tbody/tr') if row.xpath('./th')), None)
        if heading is None:
            continue
        labels = [registry.normalize(cell.text_content()) for cell in heading.xpath('./th | ./td')]
        columns = {key: next((i for i, label in enumerate(labels) if label in aliases), None)
                   for key, aliases in HEADERS.items()}
        if any(columns[key] is None for key in ('title', 'opens', 'closes')):
            continue
        for tr in table.xpath('./tr[td] | ./tbody/tr[td]'):
            cells = tr.xpath('./td')
            if len(cells) != len(labels):
                continue
            title = ' '.join(cells[columns['title']].text_content().split())
            if not (PROCUREMENT.search(title) or any('tender' in label for label in labels)
                    or PAGE_LINK.search(urlsplit(current).path)):
                continue
            opens = parse_date(cells[columns['opens']].text_content())
            closes = parse_date(cells[columns['closes']].text_content())
            districts = registry.find_districts(tr.text_content())
            fixed = registry.resolve_district(source.get('scope_district') or '')
            district = fixed or (districts[0] if len(districts) == 1 else None)
            documents = list(dict.fromkeys(urldefrag(urljoin(current, href))[0] for href in tr.xpath('.//a/@href')))
            documents = [url for url in documents if allowed_url(url, hosts) and urlsplit(url).path.lower().endswith('.pdf')]
            if not (opens and closes and opens <= closes and district and documents):
                continue
            reference = (' '.join(cells[columns['reference']].text_content().split())
                         if columns['reference'] is not None else title)
            notice_type = ('Corrigendum' if re.search('corrigend', title, re.I) else
                           'Cancellation notice' if re.search('cancel', title, re.I) else 'Tender notice')
            if re.search(r'\baward\b|\bwork\s+order\b|\bresult\b', title, re.I):
                continue  # Awards need a dedicated winner/evidence extractor.
            rows.append({'id': 'public-' + hashlib.sha256(documents[0].encode()).hexdigest()[:32],
                         'title': title, 'reference': reference, 'opens': opens, 'closes': closes,
                         'district': district, 'department': 'Unclassified', 'document': documents[0],
                         'documents': documents, 'source': current, 'source_id': source['id'],
                         'authority': source['name'], 'notice_type': notice_type,
                         'checked': catalog.today().isoformat()})
    return rows


def initialize(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS collection_status (
        source_id TEXT PRIMARY KEY, checked_at TEXT NOT NULL, state TEXT NOT NULL,
        detail TEXT NOT NULL, pages INTEGER NOT NULL, imported INTEGER NOT NULL,
        candidates INTEGER NOT NULL, pending INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS collection_frontier (
        source_id TEXT NOT NULL, url TEXT NOT NULL, checked_at TEXT, depth INTEGER NOT NULL,
        PRIMARY KEY(source_id,url));
    CREATE TABLE IF NOT EXISTS collection_intake (
        id TEXT PRIMARY KEY, source_id TEXT NOT NULL, document_url TEXT NOT NULL,
        listing_url TEXT NOT NULL, title TEXT NOT NULL, evidence TEXT NOT NULL,
        first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, state TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS tenders_document_lookup ON tenders(json_extract(data,'$.document'));
    ''')


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def allowed_url(url, hosts):
    try:
        parts = urlsplit(url)
        return (parts.scheme == 'https' and parts.hostname in hosts and not parts.username
                and not parts.password and parts.port in (None, 443))
    except ValueError:
        return False


def public_host(host):
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address:
        if not address.is_global:
            raise ValueError('Source resolves to a non-public network address')
        return
    if host == 'localhost' or host.endswith(('.localhost', '.local', '.internal')):
        raise ValueError('Non-public source host')
    # A configured outbound HTTPS proxy resolves names remotely. The client still
    # restricts URLs and every redirect to the immutable registered source host.
    if getproxies().get('https'):
        return
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise ValueError('Source resolves to a non-public network address')


class AccessError(ValueError):
    def __init__(self, state, detail):
        self.state = state
        super().__init__(detail)


class Redirects(HTTPRedirectHandler):
    def __init__(self, client):
        self.client = client

    def redirect_request(self, request, fp, code, message, headers, newurl):
        self.client.validate(newurl)
        if urlsplit(request.full_url).path != '/robots.txt':
            self.client.check_policy(newurl)
        self.client.throttle()
        return super().redirect_request(request, fp, code, message, headers, newurl)


class Client:
    def __init__(self, seed):
        host = urlsplit(seed).hostname
        self.hosts = {host, host.removeprefix('www.'), 'www.' + host.removeprefix('www.')}
        self.cookies = CookieJar()
        self.opener = self.build()
        self.robots = {}
        self.last_request = 0
        self.delay = 1

    def build(self):
        site = source_tls.site(next(iter(self.hosts)))
        return build_opener(Redirects(self), HTTPCookieProcessor(self.cookies), HTTPSHandler(context=source_tls.context(site)))

    def validate(self, url):
        if not allowed_url(url, self.hosts):
            raise AccessError('redirect_review', 'Redirect or page link leaves the registered source host')
        public_host(urlsplit(url).hostname)

    def throttle(self):
        elapsed = time.monotonic() - self.last_request
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self.last_request = time.monotonic()

    def open(self, url):
        try:
            return self.opener.open(Request(url, headers={'User-Agent': AGENT}), timeout=12)
        except URLError as error:
            # The site left out its intermediate certificate: fetch it as a browser would, then retry once.
            if not source_tls.missing_issuer(error):
                raise
            try:
                learned = source_tls.learn_issuer(urlsplit(url).hostname, public_host)
            except Exception:
                learned = 0
            if not learned:
                raise error
        self.opener = self.build()
        self.throttle()
        return self.opener.open(Request(url, headers={'User-Agent': AGENT}), timeout=12)

    def raw(self, url):
        self.validate(url)
        self.throttle()
        try:
            with self.open(url) as response:
                data = response.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    raise AccessError('response_too_large', 'Response exceeds the listing size limit')
                if requires_human_verification(data, response.headers):
                    raise AccessError('human_verification', BLOCKED_MESSAGE)
                return data, response.geturl(), response.headers.get_content_type()
        except HTTPError as error:
            with error:
                body = error.read(65536)
            if requires_human_verification(body, error.headers):
                raise AccessError('human_verification', BLOCKED_MESSAGE) from None
            raise AccessError('http_error', 'HTTP ' + str(error.code) + ' from source') from None

    def check_policy(self, url):
        parts = urlsplit(url)
        origin = f'{parts.scheme}://{parts.netloc}'
        if origin not in self.robots:
            rules = RobotFileParser()
            try:
                content, _, _ = self.raw(origin + '/robots.txt')
                rules.parse(content.decode('utf-8', errors='replace').splitlines())
            except AccessError as error:
                if str(error).startswith('HTTP 404 '):
                    rules.parse([])
                else:
                    raise AccessError('robots_unavailable', str(error)) from error
            self.robots[origin] = rules
        rules = self.robots[origin]
        if not rules.can_fetch(AGENT, url):
            raise AccessError('robots_disallowed', 'Source robots.txt excludes this path')
        self.delay = max(1, rules.crawl_delay(AGENT) or 0)
        if self.delay > 60:
            raise AccessError('rate_limit_review', 'Source requires a crawl delay above 60 seconds')

    def get(self, url):
        self.check_policy(url)
        return self.raw(url)


def links_and_documents(content, current, source):
    """Keep source evidence, following only published same-host procurement links."""
    try:
        tree = html.fromstring(content)
    except (etree.ParserError, ValueError):
        raise AccessError('unsupported_layout', 'Source did not return a parseable HTML listing') from None
    host = urlsplit(current).hostname
    hosts = {host, host.removeprefix('www.'), 'www.' + host.removeprefix('www.')}
    pages, documents = [], []
    for anchor in tree.xpath('//a[@href]'):
        target = urldefrag(urljoin(current, anchor.get('href')))[0]
        if len(target) > 2000:
            continue
        label = ' '.join(anchor.text_content().split())
        parts = urlsplit(target)
        if parts.path.lower().endswith(('.pdf', '.zip', '.xls', '.xlsx', '.doc', '.docx')):
            if not allowed_url(target, hosts | DOC_HOSTS):
                continue
            context = anchor
            for parent in anchor.iterancestors():
                if parent.tag in ('tr', 'li', 'article'):
                    context = parent
                    break
                if parent.tag in ('body', 'html'):
                    break
            text = ' '.join(context.text_content().split())[:4000]
            if PROCUREMENT.search(text):
                documents.append({'url': target, 'title': (label if len(label) > 15 else text)[:500], 'evidence': text})
        elif allowed_url(target, hosts) and PAGE_LINK.search(label + ' ' + parts.path + ' ' + parts.query):
            if not any(key in target.lower() for key in ('logout', 'delete', 'javascript:')):
                pages.append(target)
    return list(dict.fromkeys(pages))[:MAX_LINKS], list({doc['url']: doc for doc in documents}.values())


def seeds(source):
    url = source.get('tender_listing_url') or source.get('base_url') or (
        'https://' + source['domain'] if source.get('domain') else None)
    if not url:
        return []
    # Only district sites with the known S3WaaS family get this candidate path.
    # It is tried, not declared verified or integrated.
    result = [url]
    if source.get('source_group') == 'Districts' and urlsplit(url).path in ('', '/'):
        result.insert(0, url.rstrip('/') + '/notice_category/tenders/')
    return result


def collect(source, *, probe=False, max_pages=MAX_PAGES, client=None, time_budget=None):
    source_id = source['id']
    checked = stamp()
    count = imported = candidates = attempts = 0
    state, detail = 'unresolved', 'No publication URL supplied; official directory mapping is needed'
    if source.get('access_state'):
        # A hijacked domain or a CAPTCHA-gated portal: never fetched; the finding is the status.
        return save_status(source_id, checked, source['access_state'], source['access_note'], 0, 0, 0)
    initial = seeds(source)
    if not initial:
        return save_status(source_id, checked, state, detail, 0, 0, 0)
    if source.get('source_group') in ('Local government directories', 'Supporting and discovery references'):
        state, detail = 'discovery_only', 'Supporting directory or record; no tender listing confirmed'
        if not probe:
            return save_status(source_id, checked, state, detail, 0, 0, 0)
    client = client or Client(initial[0])
    with catalog.connect() as db:
        db.executemany('INSERT OR IGNORE INTO collection_frontier(source_id,url,depth) VALUES (?,?,0)',
                       [(source_id, url) for url in initial])
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=60)).isoformat(timespec='seconds')
        queue = db.execute('SELECT url,depth FROM collection_frontier WHERE source_id=? AND '
                           '(checked_at IS NULL OR checked_at<=?) ORDER BY checked_at IS NOT NULL,depth,url LIMIT ?',
                           (source_id, cutoff, max_pages)).fetchall()
    if not queue:
        return status_for(source_id)
    seen = set()
    failures = []
    deadline = time.monotonic() + time_budget if time_budget else None
    while queue and attempts < max_pages:
        if deadline and time.monotonic() >= deadline:
            failures.append(('pass_budget', 'Worker pass budget reached; remaining pages are retained'))
            break
        url, depth = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        attempts += 1
        try:
            content, final_url, mime = client.raw(url) if probe else client.get(url)
            if mime not in ('text/html', 'application/xhtml+xml'):
                raise AccessError('unsupported_content', 'Source requires a PDF, API or other dedicated connector')
            count += 1
            if probe:
                state, detail = 'reachable', 'Access check only; not a validated tender integration'
                break
            next_pages, documents = links_and_documents(content, final_url, source)
            rows = []
            district = registry.resolve_district(source.get('scope_district') or '')
            if district:
                try:
                    rows = parse(content, catalog.today(), district=district, source=final_url)
                except (NoRows, ValueError):
                    pass  # Keep evidence in intake instead of inventing a general parser.
            if not rows:
                rows = structured_rows(content, final_url, source)
            for row in rows:
                row['source_id'] = source_id
                row['authority'] = source['name']
            with catalog.connect() as db:
                if rows:
                    for row in rows:
                        previous = db.execute("SELECT data FROM tenders WHERE json_extract(data,'$.document')=? LIMIT 1",
                                              (row['document'],)).fetchone()
                        if previous:
                            old = json.loads(previous[0])
                            row['id'] = old['id']
                            row['source_links'] = list(dict.fromkeys([
                                old['source'], *old.get('source_links', []), row['source']]))
                            row['documents'] = list(dict.fromkeys([*old.get('documents', [old['document']]),
                                                                  *row.get('documents', [row['document']])]))
                    store_rows(db, rows)
                    imported += len(rows)
                imported_urls = {row['document'] for row in rows}
                for doc in documents:
                    key = hashlib.sha256((source_id + '\n' + doc['url']).encode()).hexdigest()
                    db.execute('INSERT INTO collection_intake VALUES (?,?,?,?,?,?,?,?,?) '
                               'ON CONFLICT(id) DO UPDATE SET title=excluded.title,evidence=excluded.evidence,'
                               'last_seen=excluded.last_seen,state=excluded.state',
                               (key, source_id, doc['url'], final_url, doc['title'], doc['evidence'], checked, checked,
                                'imported' if doc['url'] in imported_urls else 'extraction_required'))
                for document in imported_urls:
                    db.execute('UPDATE collection_intake SET state=? WHERE document_url=?', ('imported', document))
                candidates += len(documents)
                db.execute('UPDATE collection_frontier SET checked_at=? WHERE source_id=? AND url=?',
                           (checked, source_id, url))
                if not probe and depth < 3:
                    # Keep the frontier bounded even if a portal publishes huge dynamic navigation.
                    total = db.execute('SELECT COUNT(*) FROM collection_frontier WHERE source_id=?', (source_id,)).fetchone()[0]
                    for next_url in next_pages[:max(0, 500 - total)]:
                        db.execute('INSERT OR IGNORE INTO collection_frontier(source_id,url,depth) VALUES (?,?,?)',
                                   (source_id, next_url, depth + 1))
                        if next_url not in seen:
                            queue.append((next_url, depth + 1))
                elif next_pages:
                    failures.append(('discovery_limit', 'Discovery depth limit reached; dedicated pagination needs validation'))
            state = 'collecting' if imported else 'extraction_required' if candidates else 'connector_required'
            detail = ('Collected notices with published dates and district evidence' if imported else
                      'Documents saved in intake; metadata extraction is required' if candidates else
                      'Page accessible; no supported tender records extracted')
        except Exception as error:
            failures.append((getattr(error, 'state', 'fetch_error'), (type(error).__name__ + ': ' + str(error))[:300]))
            with catalog.connect() as db:
                db.execute('UPDATE collection_frontier SET checked_at=? WHERE source_id=? AND url=?',
                           (checked, source_id, url))
            if getattr(error, 'state', '') in ('human_verification', 'robots_disallowed', 'rate_limit_review'):
                break
    if failures:
        state, detail = failures[0] if not count else ('partial', detail + '; ' + failures[0][1])
    return save_status(source_id, checked, state, detail, count, imported, candidates)


def save_status(source_id, checked, state, detail, pages, imported, candidates):
    with catalog.connect() as db:
        pending = db.execute('SELECT COUNT(*) FROM collection_frontier WHERE source_id=? AND checked_at IS NULL', (source_id,)).fetchone()[0]
        if pending and state in ('collecting', 'extraction_required', 'connector_required'):
            state = 'partial'
            detail += '; remaining discovered pages will resume next pass'
        db.execute('INSERT OR REPLACE INTO collection_status VALUES (?,?,?,?,?,?,?,?)',
                   (source_id, checked, state, detail, pages, imported, candidates, pending))
    return dict(source_id=source_id, checked_at=checked, state=state, detail=detail,
                pages=pages, imported=imported, candidates=candidates, pending=pending)


def status_for(source_id):
    with catalog.connect() as db:
        cursor = db.execute('SELECT * FROM collection_status WHERE source_id=?', (source_id,))
        row = cursor.fetchone()
        return dict(zip([col[0] for col in cursor.description], row)) if row else {'source_id': source_id, 'state': 'never_run'}


def overview(db):
    cursor = db.execute('SELECT * FROM collection_status ORDER BY source_id')
    rows = [dict(zip([col[0] for col in cursor.description], row)) for row in cursor]
    return {'sources': rows, 'intake': dict(db.execute('SELECT state,COUNT(*) FROM collection_intake GROUP BY state'))}


def run(sources=None, *, probe=False, max_pages=MAX_PAGES):
    selected = sources if sources is not None else [source for source in registry.SOURCES if not source.get('district')]
    # Sources on one host run sequentially; never send concurrent discovery crawls to it.
    groups = {}
    for source in selected:
        url = seeds(source)
        host = urlsplit(url[0]).hostname.removeprefix('www.') if url else source['id']
        groups.setdefault(host, []).append(source)

    def group(items):
        results = []
        client = Client(seeds(items[0])[0]) if seeds(items[0]) else None
        for source in items:
            result = collect(source, probe=probe, max_pages=max_pages, client=client)
            print(json.dumps(result), flush=True)
            results.append(result)
        return results

    with ThreadPoolExecutor(max_workers=6) as pool:
        return [result for group_result in pool.map(group, groups.values()) for result in group_result]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe', action='store_true')
    parser.add_argument('--source', help='One registry source ID')
    parser.add_argument('--max-pages', type=int, choices=range(1, 51), default=MAX_PAGES)
    args = parser.parse_args()
    catalog.initialize()
    selected = None
    if args.source:
        selected = [source for source in registry.SOURCES if source['id'] == args.source]
        if not selected:
            parser.error('Unknown registered source')
    run(selected, probe=args.probe, max_pages=args.max_pages)


if __name__ == '__main__':
    main()
