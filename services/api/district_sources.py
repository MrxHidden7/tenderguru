"""Public district listing adapters and one-pass source synchronization."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
import json
import re
import time
from urllib.parse import urljoin, urlsplit
from lxml import html
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

from .catalog import connect, initialize, today
from . import ai, docread, source_tls
from .classify import reclassify_all
from .worktype import reclassify_all as reclassify_work_types
from .import_bankura import NoRows, parse, store_rows
from .registry import SOURCES as REGISTRY
from .source_access import BLOCKED_MESSAGE, ERROR_BODY_LIMIT, requires_human_verification

# The registry is the single list of district sources: a source is synchronised when it names a district
# and its connector is available. Adding a district means adding one registry row.
SOURCES = {row['district']: row['tender_listing_url'] for row in REGISTRY
           if row.get('district') and row['connector_status'] in ('connector_available', 'integrated')}
MAX_BYTES = 2_000_000
# The S3WaaS district template's own message for a category with nothing published.
EMPTY_LISTING = re.compile(r'Sorry, no notice matched this category', re.I)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def import_district(district, contents, captured):
    rows = parse(contents, captured, district=district, source=SOURCES[district])
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        store_rows(db, rows)
    return len(rows)


def next_listing_page(base, current, content):
    """Only follow a published next link inside this district listing."""
    tree = html.fromstring(content)
    for link in tree.xpath('//a[@href]'):
        labels = {link.get('aria-label', '').lower(), link.text_content().strip().lower()}
        if 'next' not in link.get('rel', '').lower().split() and not labels.intersection(
                {'next', 'next page', 'next »', 'next →', '»'}):
            continue
        candidate = urljoin(current, link.get('href'))
        parts = urlsplit(candidate)
        origin = urlsplit(base)
        if (parts.scheme == 'https' and parts.netloc == origin.netloc
                and parts.path.startswith(origin.path) and not parts.fragment):
            return candidate
    return None


def sync(district):
    error = None
    count = 0
    base = SOURCES[district]
    url = base
    seen = set()
    opener = build_opener(NoRedirect(), HTTPSHandler(context=source_tls.context()))
    try:
        while url and url not in seen and len(seen) < 20:
            seen.add(url)
            request = Request(url, headers={'User-Agent': 'TenderGuru/0.4 (district procurement listings)'})
            with opener.open(request, timeout=15) as response:
                content = response.read(MAX_BYTES + 1)
                if requires_human_verification(content, response.headers):
                    raise ValueError(BLOCKED_MESSAGE)
                if response.headers.get_content_type() != 'text/html':
                    raise ValueError('Unexpected content type')
            if len(content) > MAX_BYTES:
                raise ValueError('Source exceeded the maximum response size')
            try:
                count += import_district(district, content, today())
            except NoRows:
                # An empty page after the first is simply the end of the listing. An empty first page means the
                # layout changed, unless the site says outright that the category has no notices today.
                if len(seen) == 1 and not EMPTY_LISTING.search(content.decode('utf-8', errors='replace')):
                    raise
                break
            url = next_listing_page(base, url, content)
            if url and url not in seen:
                time.sleep(1)
    except HTTPError as problem:
        error = str(problem)[:240]
        try:
            with problem:
                if requires_human_verification(problem.read(ERROR_BODY_LIMIT), problem.headers):
                    error = BLOCKED_MESSAGE
        except (OSError, AttributeError):
            pass  # Preserve the HTTP failure if the response body is unavailable.
    except (URLError, TimeoutError, OSError, ValueError) as problem:
        error = str(problem)[:240]
    except Exception as problem:  # a bug or odd page in one district must not stop the other districts
        error = (type(problem).__name__ + ': ' + str(problem))[:240]
    with connect() as db:
        db.execute('INSERT INTO source_runs(district,checked_at,records,error) VALUES (?,?,?,?)',
                   (district, datetime.now(timezone.utc).isoformat(), count, error))
    return {'district': district, 'records': count, 'error': error}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--district', choices=SOURCES)
    cli.add_argument('--hourly', action='store_true', help='Run immediately and schedule a non-overlapping check each hour.')
    args = cli.parse_args()
    if args.hourly:
        command = [sys.executable, '-u', '-m', 'services.api.district_sources']
        if args.district:
            command += ['--district', args.district]
        while True:
            started = time.monotonic()
            subprocess.run(command, check=False)
            time.sleep(max(0, 3600 - (time.monotonic() - started)))
    initialize()
    districts = [args.district] if args.district else SOURCES
    with ThreadPoolExecutor(max_workers=4) as workers:
        results = list(workers.map(sync, districts))
    with connect() as db:  # also applies improved rules to notices that have dropped off the district pages
        classification = {'departments': reclassify_all(db), 'work_types': reclassify_work_types(db)}
    reading = None
    with connect() as db:
        automatic = ai.settings(db)['auto_read']
    if automatic:  # costs money, so only when an operator turned it on; the usual spending limits still apply
        try:
            reading = docread.run(docread.AUTO_LIMIT)
        except Exception as problem:  # never let document reading fail the district sync
            reading = {'error': (type(problem).__name__ + ': ' + str(problem))[:200]}
    print(json.dumps(results, indent=2))
    print(json.dumps({'classification': classification, 'document_reading': reading}))
    return int(any(item['error'] for item in results))


if __name__ == '__main__':
    raise SystemExit(main())
