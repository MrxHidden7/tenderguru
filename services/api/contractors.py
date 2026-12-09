"""Contractor profiles derived from published award records.

Rules:
- Identity is an exact match on a normalised legal name. Similar but different
  names are reported as possible duplicates and are never merged automatically;
  only an operator's recorded, reversible decision joins two profiles.
- Award values in different currencies are never added together.
- Contacts come only from award records that carry their own public source URL.
- A project district is where work was awarded; no registered business district
  is stored because the sources do not publish one.
"""
import difflib
import json
import re
from collections import Counter
from decimal import Decimal

from .catalog import connect
from .registry import resolve_district

SUFFIXES = {'ltd': 'limited', 'pvt': 'private', 'co': 'company', 'corp': 'corporation'}
NOTE = 'Disclosed award values are published contract values, not company revenue or profit.'
CORRECTION_KINDS = ('correction', 'removal')


def normalize_name(name):
    text = name.casefold().replace('&', ' and ')
    tokens = [SUFFIXES.get(t, t) for t in re.sub(r'[^a-z0-9]+', ' ', text).split()]
    return ' '.join(tokens)


def contractor_id(name):
    return 'c-' + re.sub(r'[^a-z0-9]+', '-', normalize_name(name)).strip('-')[:80]


def load_awards():
    with connect() as db:
        return [json.loads(data) for (data,) in db.execute('SELECT data FROM awards')]


def _money_summary(awards):
    by_currency = {}
    for award in awards:
        if award.get('amount'):
            by_currency.setdefault(award['currency'], []).append(Decimal(award['amount']))
    return {cur: {'count': len(values), 'total': str(sum(values)),
                  'average': str((sum(values) / len(values)).quantize(Decimal('.01'))),
                  'largest': str(max(values))} for cur, values in sorted(by_currency.items())}


def _contacts(awards):
    seen, contacts = set(), []
    for award in awards:
        if not award.get('contact_source'):
            continue
        for kind, key in (('email', 'business_email'), ('website', 'website')):
            value = award.get(key)
            if value and (kind, value) not in seen:
                seen.add((kind, value))
                contacts.append({'type': kind, 'value': value, 'source': award['contact_source'],
                                 'award_id': award['id']})
    return contacts


def load_merges():
    try:
        with connect() as db:
            return dict(db.execute('SELECT alias_id, target_id FROM contractor_merges'))
    except Exception:  # table not created yet
        return {}


def canonical(cid, merges):
    """Follow merge decisions to the final profile id (guarding against loops)."""
    seen = set()
    while cid in merges and cid not in seen:
        seen.add(cid)
        cid = merges[cid]
    return cid


def merge(db, actor_id, alias_id, target_id, ids_known):
    """An operator decides that two name variants are the same firm. The decision is stored, reversible and audited by the caller."""
    merges = dict(db.execute('SELECT alias_id, target_id FROM contractor_merges'))
    alias_final, target_final = canonical(alias_id, merges), canonical(target_id, merges)
    if alias_id not in ids_known or target_id not in ids_known:
        raise ValueError('Both contractors must exist.')
    if alias_final == target_final:
        raise ValueError('Those are already the same contractor.')
    db.execute('INSERT INTO contractor_merges VALUES (?,?,?,datetime(\'now\'))', (alias_final, target_final, actor_id))
    # anything that pointed at the alias now follows it to the target through canonical()
    return {'merged': alias_final, 'into': target_final}


def unmerge(db, alias_id):
    if not db.execute('DELETE FROM contractor_merges WHERE alias_id=?', (alias_id,)).rowcount:
        raise ValueError('No merge was recorded for that contractor.')
    return {'unmerged': alias_id}


def list_merges(db):
    return [dict(zip(('alias', 'target', 'by', 'at'), row)) for row in
            db.execute('SELECT alias_id, target_id, decided_by, decided_at FROM contractor_merges ORDER BY decided_at DESC')]


def build_profiles(awards=None):
    awards = load_awards() if awards is None else awards
    merges = load_merges()
    groups = {}
    for award in awards:
        groups.setdefault(canonical(contractor_id(award['contractor']), merges), []).append(award)
    profiles = {}
    for cid, rows in groups.items():
        names = Counter(row['contractor'] for row in rows)
        legal = sorted(names, key=lambda n: (-names[n], n))[0]
        dated = sorted(row['awarded'] for row in rows if row.get('awarded'))
        contacts = _contacts(rows)
        profiles[cid] = {
            'id': cid, 'name': legal, 'aliases': sorted(set(names) - {legal}),
            'award_count': len({row['id'] for row in rows}),
            'values': _money_summary(rows),
            'undisclosed_value_count': sum(1 for row in rows if not row.get('amount')),
            'departments': sorted({row['department'] for row in rows}),
            'project_districts': sorted({row['district'] for row in rows}),
            'categories': sorted({row['category'] for row in rows}),
            'earliest_award': dated[0] if dated else None, 'latest_award': dated[-1] if dated else None,
            'contacts': contacts, 'contact_available': bool(contacts),
            'registered_district': None,
            'awards': sorted(rows, key=lambda row: (row.get('awarded') or '', row['id']), reverse=True),
            'note': NOTE,
        }
    return profiles


def summary(profile):
    return {key: profile[key] for key in ('id', 'name', 'award_count', 'values', 'departments',
                                          'project_districts', 'categories', 'latest_award',
                                          'contact_available')}


def possible_duplicates(profiles, threshold=0.88):
    """Pairs of distinct contractors with very similar names, for human review only."""
    items = sorted((cid, normalize_name(p['name'])) for cid, p in profiles.items())
    pairs = []
    for index, (a_id, a) in enumerate(items):
        for b_id, b in items[index + 1:]:
            ratio = difflib.SequenceMatcher(None, a, b).ratio()
            if ratio >= threshold:
                pairs.append({'a': a_id, 'b': b_id, 'similarity': round(ratio, 3)})
    return pairs


def find_contractors(q='', district='', department='', category='', min_awards=1,
                     has_email=False, has_website=False, has_contact=False, limit=100):
    districts = {(resolve_district(p) or p.strip()).casefold() for p in district.split(',') if p.strip()}
    terms = q.casefold().split()
    results = []
    for profile in build_profiles().values():
        if districts and not districts & {d.casefold() for d in profile['project_districts']}:
            continue
        if department and department.casefold() not in {d.casefold() for d in profile['departments']}:
            continue
        if category and category.casefold() not in {c.casefold() for c in profile['categories']}:
            continue
        if profile['award_count'] < min_awards:
            continue
        kinds = {c['type'] for c in profile['contacts']}
        if (has_email and 'email' not in kinds) or (has_website and 'website' not in kinds) \
                or (has_contact and not profile['contact_available']):
            continue
        searchable = ' '.join([profile['name'], *profile['aliases'],
                               *(a['title'] for a in profile['awards'])]).casefold()
        if all(term in searchable for term in terms):
            results.append(summary(profile))
    return sorted(results, key=lambda p: (-p['award_count'], p['name']))[:limit]


def compare(ids):
    profiles = build_profiles()
    rows = []
    for cid in ids:
        if cid not in profiles:
            return None
        rows.append(summary(profiles[cid]) | {'largest': {c: v['largest'] for c, v in profiles[cid]['values'].items()},
                                              'note': NOTE})
    return rows


def initialize_contractors(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS saved_contractors (user_id INTEGER REFERENCES users(id), contractor_id TEXT NOT NULL, PRIMARY KEY(user_id, contractor_id));
    CREATE TABLE IF NOT EXISTS contractor_merges (alias_id TEXT PRIMARY KEY, target_id TEXT NOT NULL, decided_by INTEGER, decided_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS contractor_corrections (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), contractor_id TEXT NOT NULL,
        kind TEXT NOT NULL CHECK (kind IN ('correction','removal')), field TEXT NOT NULL, message TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved','rejected')), created_at TEXT NOT NULL);
    """)
