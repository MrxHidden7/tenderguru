"""Public district listing adapters and one-pass source synchronization."""
import argparse
import json
import time
from urllib.parse import urljoin, urlsplit
from lxml import html
from datetime import datetime, timezone
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .catalog import SOURCE, connect, initialize, today
from .import_bankura import parse, store_rows

SOURCES = {
    'Bankura': SOURCE,
    'Birbhum': 'https://birbhum.gov.in/notice_category/tenders/',
    'Purulia': 'https://purulia.gov.in/notice_category/tenders/',
    'Howrah': 'https://howrah.gov.in/notice_category/tender-and-quotation/',
}
MAX_BYTES = 2_000_000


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
    opener = build_opener(NoRedirect())
    try:
        while url and url not in seen and len(seen) < 20:
            seen.add(url)
            request = Request(url, headers={'User-Agent': 'TenderGuru/0.4 (district procurement listings)'})
            with opener.open(request, timeout=15) as response:
                if response.headers.get_content_type() != 'text/html':
                    raise ValueError('Unexpected content type')
                content = response.read(MAX_BYTES + 1)
            if len(content) > MAX_BYTES:
                raise ValueError('Source exceeded the maximum response size')
            count += import_district(district, content, today())
            url = next_listing_page(base, url, content)
            if url and url not in seen:
                time.sleep(1)
    except (URLError, TimeoutError, OSError, ValueError) as problem:
        error = str(problem)[:240]
    with connect() as db:
        db.execute('INSERT INTO source_runs(district,checked_at,records,error) VALUES (?,?,?,?)',
                   (district, datetime.now(timezone.utc).isoformat(), count, error))
    return {'district': district, 'records': count, 'error': error}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--district', choices=SOURCES)
    args = cli.parse_args()
    initialize()
    results = [sync(district) for district in ([args.district] if args.district else SOURCES)]
    print(json.dumps(results, indent=2))
    return int(any(item['error'] for item in results))


if __name__ == '__main__':
    raise SystemExit(main())
