"""Import only explicitly labelled PDF facts, retaining page quotes for every field."""
import hashlib
import json
import re

from . import catalog, registry, source_fetch
from .import_bankura import store_rows

LABELS = {
    'opens': r'(?:publication date|publishing date|date of publication|date of issue)',
    'closes': r'(?:bid submission end date|submission deadline|closing date|last date (?:and time )?of (?:bid )?submission)',
    'reference': r'(?:tender reference (?:number|no\.? )|tender reference|tender no\.?|nit no\.?|tender id)',
    'district': r'(?:district|work location|place of execution|delivery location)',
    'title': r'(?:name of work|name of the work|tender title)',
}


def labelled(pages, key):
    found = []
    pattern = re.compile(r'^\s*' + LABELS[key] + r'\s*[:\-]\s*([^\r\n]{1,500})', re.I | re.M)
    for number, page in enumerate(pages, 1):
        for match in pattern.finditer(page):
            value = match[1].strip()
            if key in {'opens', 'closes'}:
                dates = source_fetch.DATE.findall(value)
                value = source_fetch.parse_date(value) if len(dates) == 1 else None
            elif key == 'district':
                districts = registry.find_districts(value)
                value = districts[0] if len(districts) == 1 else None
            if value:
                found.append({'value': value, 'page': number, 'quote': match[0].strip()[:600]})
    if len({item['value'] for item in found}) == 1:
        return found[0]
    return None


def facts(pages):
    return {key: labelled(pages, key) for key in LABELS}


def import_notice(url, pages):
    metadata = facts(pages)
    if not all(metadata.get(key) for key in ('opens', 'closes', 'reference', 'district')):
        return {'state': 'metadata_required'}
    if metadata['opens']['value'] > metadata['closes']['value']:
        return {'state': 'invalid_date_range'}
    with catalog.connect() as db:
        intake = db.execute('SELECT source_id,listing_url,title FROM collection_intake WHERE document_url=? LIMIT 1', (url,)).fetchone()
        if not intake:
            return {'state': 'no_listing_evidence'}
        source_id, listing, title = intake
        if not any(source['id'] == source_id for source in registry.SOURCES):
            return {'state': 'unregistered_source'}
        combined = '\n'.join(pages[:10])
        if re.search(r'\baward of contract\b|\bsuccessful bidder\b|\bwork order\b', combined, re.I):
            return {'state': 'award_document'}
        if not source_fetch.PROCUREMENT.search(combined):
            return {'state': 'not_tender_evidence'}
        existing = db.execute("SELECT data FROM tenders WHERE json_extract(data,'$.document')=?", (url,)).fetchone()
        # Listing metadata and operator corrections remain authoritative for existing records.
        if existing:
            return {'state': 'already_indexed', 'id': json.loads(existing[0])['id']}
        record = {key: metadata[key]['value'] for key in ('opens', 'closes', 'reference', 'district')}
        record.update(id='pdf-' + hashlib.sha256(url.encode()).hexdigest()[:32],
                      title=metadata['title']['value'] if metadata['title'] else title,
                      department='Unclassified', document=url, documents=[url], source=listing,
                      source_id=source_id, checked=str(catalog.today()),
                      notice_type='Corrigendum' if re.search(r'\bcorrigendum\b', combined, re.I) else
                                  'Cancellation notice' if re.search(r'\bcancellation\b', combined, re.I) else 'Tender notice',
                      document_basis={'method': 'labelled-pdf-v1', 'fields': metadata})
        store_rows(db, [record])
        db.execute("UPDATE collection_intake SET state='imported' WHERE document_url=?", (url,))
    return {'state': 'imported', 'id': record['id']}
