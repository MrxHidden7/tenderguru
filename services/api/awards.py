import json
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, HttpUrl, StringConstraints, model_validator

from .catalog import ROOT, connect

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]


class Award(BaseModel):
    id: Annotated[str, StringConstraints(pattern=r'^[a-z0-9-]{1,100}$')]
    contractor: ShortText
    title: ShortText
    reference: ShortText
    district: ShortText
    department: ShortText
    category: ShortText
    awarded: date | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=2)
    currency: Literal['USD', 'INR'] = 'INR'
    source: HttpUrl
    website: HttpUrl | None = None
    business_email: Annotated[str, StringConstraints(max_length=254, pattern=r'^[a-zA-Z0-9._+\-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')] | None = None
    contact_source: HttpUrl | None = None

    @model_validator(mode='after')
    def provenance(self):
        if (self.website or self.business_email) and not self.contact_source:
            raise ValueError('A public business contact requires its own source URL.')
        return self


def initialize_awards(db, *, seed=True):
    db.execute('CREATE TABLE IF NOT EXISTS awards (id TEXT PRIMARY KEY, data TEXT NOT NULL)')
    if not seed:
        return
    seeds = json.loads((ROOT / 'data/awards.json').read_text(encoding='utf-8'))
    for row in seeds:
        current = db.execute('SELECT data FROM awards WHERE id=?', (row['id'],)).fetchone()
        if current is None:
            db.execute('INSERT INTO awards VALUES (?,?)', (row['id'], Award.model_validate(row).model_dump_json()))
        else:
            record = json.loads(current[0])
            if (row.get('contact_source') and not record.get('contact_source')
                    and record['source'] == row['source'] and record['contractor'] == row['contractor']):
                for key in ('contact_source', 'website', 'business_email'):
                    record[key] = row.get(key)
                db.execute('UPDATE awards SET data=? WHERE id=?',
                           (Award.model_validate(record).model_dump_json(), row['id']))


def find_awards(q='', district='', department='', category='', limit=100):
    with connect() as db:
        rows = [json.loads(data) for (data,) in db.execute('SELECT data FROM awards')]
    terms = q.casefold().split()
    matches = []
    for row in rows:
        if any(value and row[key].casefold() != value.casefold()
               for key, value in [('district', district), ('department', department), ('category', category)]):
            continue
        searchable = ' '.join(row[key] for key in ('contractor', 'title', 'reference', 'district', 'department', 'category')).casefold()
        if all(term in searchable for term in terms):
            matches.append(row)
    return sorted(matches, key=lambda row: (row['awarded'] or '', row['id']), reverse=True)[:limit]


# ---------------------------------------------------------------- awards recorded from official award notices

NOTICE_PREFIX = 'notice-'


def award_from_notice(tender, contractor, department, category, amount=None, awarded=None):
    """Build an Award whose source is the official award notice itself. The operator supplies what the notice says."""
    if tender.get('notice_type') != 'Award notice':
        raise ValueError('Only an official award notice can be recorded as an award.')
    return Award(id=NOTICE_PREFIX + tender['id'], contractor=contractor, title=tender['title'][:240],
                 reference=(tender.get('reference') or tender['title'])[:240], district=tender['district'], department=department,
                 category=category, awarded=awarded, amount=amount, source=tender['document'])