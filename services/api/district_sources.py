"""Public district listing adapters and one-pass source synchronization."""
import argparse
import json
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


def sync(district):
    request = Request(SOURCES[district], headers={'User-Agent': 'TenderGuru/0.3 (district tender catalogue)'})
    error = None
    count = 0
    try:
        with build_opener(NoRedirect()).open(request, timeout=15) as response:
            if response.headers.get_content_type() != 'text/html':
                raise ValueError('Unexpected content type')
            content = response.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise ValueError('Source exceeded the maximum response size')
        count = import_district(district, content, today())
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
