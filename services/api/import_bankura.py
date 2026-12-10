"""Import an administrator-supplied capture of Bankura's public tender table."""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from lxml import etree, html

from . import classify, worktype
from .catalog import SOURCE, connect, initialize

# An award notice reports who won, not an invitation to bid. Titles that also invite offers stay tender notices.
AWARD_NOTICE = re.compile(r'\bwork\s*orders?\b|\btender\s+results?\b|\bresults?\s+of\s+(?:the\s+)?(?:e-?)?tenders?\b|\baward\s+of\s+(?:contract|work)\b|\bnotice\s+of\s+award\b|\bacceptance\s+of\s+(?:the\s+)?(?:e-?)?tender\b|\bletter\s+of\s+acceptance\b', re.I)
INVITATION = re.compile(r'\binvit|\bnotice\s+inviting\b|\bexpression\s+of\s+interest\b|\be-?\s?tender\s+notice\b|\bquotation\b', re.I)

DOCUMENT_ID = re.compile(r'/(\d{10,25})\.pdf$', re.IGNORECASE)


class NoRows(ValueError):
    """The page parsed but holds no tender table rows (for example, an empty last page)."""


def parse(contents, checked, *, district='Bankura', source=SOURCE):
    try:
        tree = html.fromstring(contents)
    except etree.ParserError as error:
        raise ValueError('The capture does not contain an HTML document.') from error
    rows = []
    expected = ('title', 'description', 'start date', 'end date', 'file')
    for table in tree.xpath('//table'):
        headers = [' '.join(cell.text_content().casefold().split()) for cell in table.xpath('.//th')]
        if not set(expected).issubset(headers):
            continue
        if len(headers) != len(expected):
            raise ValueError('Unexpected tender table headers.')
        columns = [headers.index(name) for name in expected]
        for tr in table.xpath('.//tr[td]'):
            visible_cells = tr.xpath('./td')
            if len(visible_cells) != len(headers):
                raise ValueError('Unexpected number of columns in tender table.')
            cells = [visible_cells[index] for index in columns]
            references = []
            for href in cells[4].xpath('.//a/@href'):
                url = urljoin(source, href)
                parts = urlsplit(url)
                match = DOCUMENT_ID.search(parts.path)
                if parts.scheme == 'https' and parts.netloc in {'cdn.s3waas.gov.in', 'cdnbbsr.s3waas.gov.in'} and match:
                    references.append((match[1], url))
            if not references:
                raise ValueError('Expected an official PDF link in each tender row.')
            document_id, url = references[0]
            documents = list(dict.fromkeys(item[1] for item in references))
            if district != 'Bankura':
                document_id = district.casefold() + '-' + document_id
            title, reference, start, end = [' '.join(cell.text_content().split()) for cell in cells[:4]]
            opens, closes = (datetime.strptime(value, '%d/%m/%Y').date() for value in (start, end))
            if not title or closes < opens:
                raise ValueError('Invalid title or date range.')
            label = title.casefold()
            notice_type = ('Cancellation notice' if 'cancellation' in label else
                           'Corrigendum' if 'corrigendum' in label else
                           'Award notice' if AWARD_NOTICE.search(title) and not INVITATION.search(title) else 'Tender notice')
            rows.append(dict(id=document_id, title=title, reference=reference, opens=opens.isoformat(),
                             closes=closes.isoformat(), department='Unclassified', district=district,
                             document=url, documents=documents, notice_type=notice_type, source=source, checked=checked.isoformat()))
    if not rows:
        raise NoRows('No tender rows found in the page.')
    # A site sometimes attaches one PDF to two notices. The PDF can only be one of them, so keep the
    # first (newest) row and drop the rest rather than rejecting the whole page.
    unique = {}
    for row in rows:
        unique.setdefault(row['id'], row)
    return list(unique.values())


def store_rows(db, rows):
    for row in rows:
        existing = db.execute('SELECT data FROM tenders WHERE id=?', (row['id'],)).fetchone()
        if existing:
            previous = json.loads(existing[0])
            if previous['checked'] > row['checked']:
                continue
            row['department'] = previous['department']
            row = previous | row
        row = worktype.apply(classify.apply(row))
        if existing:
            from . import manage
            manage.record_version(db, previous, row)
        db.execute('INSERT INTO tenders VALUES (?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',
                   (row['id'], json.dumps(row)))

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('html_file', type=Path)
    cli.add_argument('--checked', required=True, type=datetime.fromisoformat,
                     help='Date the official HTML was captured, as YYYY-MM-DD')
    args = cli.parse_args()
    rows = parse(args.html_file.read_bytes(), args.checked.date())
    initialize()
    with connect() as db:
        store_rows(db, rows)
    print(f'Processed {len(rows)} notices from the supplied Bankura capture.')


if __name__ == '__main__':
    main()
