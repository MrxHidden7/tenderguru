"""Deterministic tender insight that needs no AI key: side-by-side comparison, similar tenders, relevance ranking of
search results, and the published change history of a notice.

Everything here is computed from the district listings themselves. Nothing is inferred about documents; the
comparison states what each listing carries and says plainly when a value is not disclosed.
"""
import json
import math
import re
from datetime import date

from . import manage

PUBLIC_CHANGE_FIELDS = ('title', 'reference', 'opens', 'closes', 'document', 'documents', 'emd', 'official', 'notice_type', 'department', 'district')
STOP = frozenset('the of and for to in at a an on by with from work works tender notice e nit no'.split())


def tokens(text):
    return [t for t in re.findall(r'[a-z0-9]+', (text or '').casefold()) if t not in STOP and len(t) > 1]


def row_text(row):
    return ' '.join([row.get('title') or '', row.get('reference') or '', row.get('department') or '', row.get('district') or '',
                     (row.get('work_summary') or {}).get('text', ''), ' '.join(row.get('work_types') or [])])


def relevance(rows, query, k1=1.4, b=0.75):
    """BM25 score per tender id for the query terms. Used to order search results; it does not decide what matches."""
    terms = list(dict.fromkeys(tokens(query)))
    if not terms or not rows:
        return {}
    docs = {row['id']: tokens(row_text(row)) for row in rows}
    average = sum(len(d) for d in docs.values()) / len(docs) or 1
    scores = {}
    for term in terms:
        containing = sum(1 for d in docs.values() if term in d)
        idf = math.log(1 + (len(docs) - containing + 0.5) / (containing + 0.5))
        for tender_id, words in docs.items():
            frequency = words.count(term)
            if frequency:
                scores[tender_id] = scores.get(tender_id, 0) + idf * frequency * (k1 + 1) / (frequency + k1 * (1 - b + b * len(words) / average))
    return scores


def similar(target, rows, today, limit=5):
    """Tenders worth looking at next: shared work type, department, district and title words. Closed ones come last."""
    mine = set(tokens(target.get('title')))
    types = set(target.get('categories') or [])
    found = []
    for row in rows:
        if row['id'] == target['id'] or row.get('notice_type') in ('Cancellation notice', 'Award notice'):
            continue
        why, score = [], 0.0
        shared = types & set(row.get('categories') or [])
        if shared:
            score += 3
            why.append('same work type')
        if row.get('department') and row['department'] == target.get('department') and row['department'] != 'Unclassified':
            score += 2
            why.append('same department')
        if row['district'] == target['district']:
            score += 1
            why.append('same district')
        theirs = set(tokens(row.get('title')))
        overlap = len(mine & theirs) / len(mine | theirs) if mine | theirs else 0
        if overlap >= 0.25:
            score += 4 * overlap
            why.append('similar title')
        if score < 3:  # a single weak match (just the district) is not a recommendation
            continue
        closed = date.fromisoformat(row['closes']) < today
        found.append((closed, -score, row['closes'], row['id'], row, why))
    found.sort(key=lambda item: item[:4])
    return [{'tender': row, 'why': why} for *_, row, why in found[:limit]]


def live_corrigendum_ids(rows, today):
    """Track active listings and corrigenda of a uniquely identified open parent."""
    day = today.isoformat()
    parents = {}
    for row in rows:
        reference = re.sub(r'\W+', '', (row.get('reference') or '').casefold())
        if reference and row.get('notice_type', 'Tender notice') == 'Tender notice':
            parents.setdefault((row['district'], reference), []).append(row)

    active = set()
    for row in rows:
        if row.get('notice_type') != 'Corrigendum' or row['opens'] > day:
            continue
        reference = re.sub(r'\W+', '', (row.get('reference') or '').casefold())
        found = parents.get((row['district'], reference), [])
        if len(found) == 1:
            parent = found[0]
            is_live = parent['opens'] <= day <= parent['closes']
        else:
            is_live = day <= row['closes']
        if is_live:
            active.add(row['id'])
    return active


def corrigenda(target, rows, limit=10):
    """Corrigendum notices that belong to this tender: same district and the same reference, or a mostly shared title."""
    own_ref = re.sub(r'\W+', '', (target.get('reference') or '').casefold())
    mine = set(tokens(target.get('title')))
    found = []
    for row in rows:
        if row['id'] == target['id'] or row.get('notice_type') != 'Corrigendum' or row['district'] != target['district']:
            continue
        ref = re.sub(r'\W+', '', (row.get('reference') or '').casefold())
        theirs = set(tokens(row.get('title')))
        overlap = len(mine & theirs) / len(mine | theirs) if mine | theirs else 0
        if (own_ref and ref and own_ref == ref) or overlap >= 0.5:
            found.append(row)
    found.sort(key=lambda r: (r['opens'], r['id']), reverse=True)
    return found[:limit]


def money(row):
    budget = row['budget']
    return f"{budget['label']} · ₹{int(float(budget['amount'])):,}" if budget.get('amount') else budget['label']


def compare(rows, today):
    """A table with one column per tender, plus short factual notes (earliest close, lowest disclosed budget)."""
    def days(row):
        left = (date.fromisoformat(row['closes']) - today).days
        return 'Closed' if left < 0 else 'Closes today' if left == 0 else f'{left} days left'
    table = [
        ('Title', [r['title'] for r in rows]), ('District', [r['district'] for r in rows]),
        ('Department', [r.get('department') or 'Unclassified' for r in rows]),
        ('Work type', [', '.join(r.get('work_types') or []) or 'Not classified' for r in rows]),
        ('Status', [r['status'] for r in rows]), ('Published', [r['opens'] for r in rows]),
        ('Listing closes', [f"{r['closes']} ({days(r)})" for r in rows]), ('Budget', [money(r) for r in rows]),
        ('EMD', [f"₹{int(float(r['emd'])):,}" if r.get('emd') is not None else 'Not stated in the listing' for r in rows]),
        ('Reference', [r.get('reference') or '—' for r in rows]), ('Official notice', [r['document'] for r in rows]),
    ]
    notes = []
    open_rows = [r for r in rows if r['status'] in ('Open', 'Upcoming')]
    if open_rows:
        soonest = min(open_rows, key=lambda r: (r['closes'], r['id']))
        notes.append({'kind': 'earliest_close', 'tender_id': soonest['id'], 'text': f"{soonest['title']} closes first ({soonest['closes']})."})
    priced = [r for r in rows if r['budget'].get('amount')]
    if len(priced) >= 2:
        low = min(priced, key=lambda r: float(r['budget']['amount']))
        kinds = {r['budget']['label'] for r in priced}
        notes.append({'kind': 'lowest_budget', 'tender_id': low['id'],
                      'text': f"{low['title']} has the lowest disclosed budget." + (' Budgets mix official and estimated values; compare with care.' if len(kinds) > 1 else '')})
    unpriced = len(rows) - len(priced)
    if unpriced:
        notes.append({'kind': 'undisclosed', 'tender_id': None, 'text': f'{unpriced} of {len(rows)} listings do not disclose a budget.'})
    return {'tenders': [{'id': r['id'], 'title': r['title']} for r in rows], 'rows': [{'label': label, 'values': values} for label, values in table],
            'notes': notes}


def public_changes(db, tender_id):
    """What the district changed in a notice since TenderGuru first saw it (dates, title, documents, EMD). Newest first."""
    out = []
    for version in manage.versions(db, tender_id):
        changes = {k: v for k, v in version['changes'].items() if k in PUBLIC_CHANGE_FIELDS}
        if changes:
            out.append({'recorded_at': version['recorded_at'], 'changes': changes})
    return out
