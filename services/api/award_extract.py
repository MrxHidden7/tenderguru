"""Conservative winner extraction from explicitly labelled award notices with cached PDF evidence."""
import hashlib
import json
import re

from . import catalog
from .awards import Award

WINNER = re.compile(r'(?:name\s+of\s+(?:the\s+)?successful\s+bidder|contract\s+awarded\s+to)\s*[:\-]\s*([^\n\r]{3,240})', re.I)


def initialize(db):
    db.execute('CREATE TABLE IF NOT EXISTS automatic_award_evidence (award_id TEXT PRIMARY KEY, document_hash TEXT, page INTEGER, quote TEXT)')


def run():
    considered = extracted = review = 0
    with catalog.connect() as db:
        initialize(db)
        rows = db.execute("SELECT t.data,d.doc_hash,d.pages FROM tenders t JOIN document_text d "
                          "ON d.url=json_extract(t.data,'$.document') WHERE json_extract(t.data,'$.notice_type')='Award notice'").fetchall()
        for raw, digest, raw_pages in rows:
            considered += 1
            tender, pages = json.loads(raw), json.loads(raw_pages)
            matches = [(number, match) for number, page in enumerate(pages, 1) for match in WINNER.finditer(page)]
            names = {match[1].strip(' .') for _, match in matches}
            if len(names) != 1 or any(re.search(r'\b(pending|not applicable|to be|unallocated|l1 only)\b', name, re.I) for name in names):
                review += 1; continue
            number, match = matches[0]
            identifier = 'auto-award-' + hashlib.sha256(tender['document'].encode()).hexdigest()[:32]
            if db.execute("SELECT 1 FROM awards WHERE id<>? AND json_extract(data,'$.source')=?", (identifier, tender['document'])).fetchone():
                continue  # Never replace an operator-reviewed award.
            award = Award(id=identifier, contractor=next(iter(names)), title=tender['title'][:240],
                          reference=(tender.get('reference') or tender['title'])[:240], district=tender['district'],
                          department=tender['department'], category=tender.get('category') or 'Unclassified', source=tender['document'])
            db.execute('INSERT OR REPLACE INTO awards VALUES (?,?)', (identifier, award.model_dump_json()))
            db.execute('INSERT OR REPLACE INTO automatic_award_evidence VALUES (?,?,?,?)',
                       (identifier, digest, number, match[0][:500]))
            extracted += 1
    return {'considered': considered, 'extracted': extracted, 'review_required': review}
