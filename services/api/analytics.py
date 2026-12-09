"""Aggregate views of the tender catalogue for the Analytics page.

Everything here is counted from tender listings as published. Nothing is estimated beyond the budget rules already
applied to each notice, and totals of money use only official budgets (an estimate is a guess, so it is never added in).
"""
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal

from .registry import category_by_slug

# Approximate position of each district's headquarters (latitude, longitude), used only to place a marker on the map.
DISTRICT_POSITIONS = {
    'Alipurduar': (26.49, 89.53), 'Bankura': (23.23, 87.07), 'Birbhum': (23.91, 87.53),
    'Cooch Behar': (26.32, 89.45), 'Dakshin Dinajpur': (25.22, 88.77), 'Darjeeling': (27.04, 88.26),
    'Hooghly': (22.90, 88.40), 'Howrah': (22.59, 88.31), 'Jalpaiguri': (26.54, 88.72),
    'Jhargram': (22.45, 86.99), 'Kalimpong': (27.06, 88.47), 'Kolkata': (22.57, 88.36),
    'Malda': (25.00, 88.14), 'Murshidabad': (24.10, 88.25), 'Nadia': (23.40, 88.50),
    'North 24 Parganas': (22.72, 88.48), 'Paschim Bardhaman': (23.68, 86.98),
    'Paschim Medinipur': (22.42, 87.32), 'Purba Bardhaman': (23.23, 87.86),
    'Purba Medinipur': (22.30, 87.92), 'Purulia': (23.33, 86.36),
    'South 24 Parganas': (22.15, 88.40), 'Uttar Dinajpur': (25.62, 88.12),
}
TOP = 10
WEEKS = 8
HORIZON_DAYS = 14


def _is_tender(row):
    return row.get('notice_type', 'Tender notice') == 'Tender notice'


def _top(counter, limit=TOP):
    ranked = sorted(counter.items(), key=lambda item: (-item[1], item[0]))
    return [{'name': name, 'count': count} for name, count in ranked[:limit]]


def build(rows, current=None, positions=None):
    """rows: decorated tender dicts (as returned by catalog.decorate). Returns plain JSON-ready data."""
    current = current or date.today()
    positions = DISTRICT_POSITIONS if positions is None else positions
    tenders = [row for row in rows if _is_tender(row)]
    open_tenders = [row for row in tenders if row['status'] == 'Open']

    by_district = {name: {'name': name, 'lat': lat, 'lon': lon, 'total': 0, 'open': 0}
                   for name, (lat, lon) in positions.items()}
    for row in tenders:
        entry = by_district.setdefault(row['district'], {'name': row['district'], 'lat': None, 'lon': None, 'total': 0, 'open': 0})
        entry['total'] += 1
        entry['open'] += row['status'] == 'Open'

    departments = Counter(row.get('department') or 'Not stated' for row in open_tenders)
    work_types, unclassified = Counter(), 0
    for row in open_tenders:
        slugs = row.get('categories') or []
        if not slugs:
            unclassified += 1
        for slug in slugs:
            category = category_by_slug(slug)
            work_types[category['name'] if category else slug] += 1

    closing = Counter(row['closes'] for row in open_tenders)
    horizon = [current + timedelta(days=offset) for offset in range(HORIZON_DAYS)]
    start_of_week = current - timedelta(days=current.weekday())
    weeks = [start_of_week - timedelta(weeks=back) for back in range(WEEKS - 1, -1, -1)]
    published = Counter()
    for row in tenders:
        opened = date.fromisoformat(row['opens'])
        monday = opened - timedelta(days=opened.weekday())
        published[monday] += 1

    budget_labels = Counter(row['budget']['label'] for row in open_tenders)
    official = [Decimal(str(row['budget']['amount'])) for row in open_tenders
                if row['budget']['label'] == 'Official Budget' and row['budget']['amount'] is not None]

    return {
        'as_of': current.isoformat(),
        'totals': {
            'notices': len(rows),
            'tenders': len(tenders),
            'open': len(open_tenders),
            'closing_in_7_days': sum(0 <= (date.fromisoformat(row['closes']) - current).days <= 7 for row in open_tenders),
            'districts_with_open_tenders': sum(1 for entry in by_district.values() if entry['open']),
        },
        'status': _top(Counter(row['status'] for row in rows), limit=20),
        'budget': {
            'open_by_budget_type': _top(budget_labels, limit=5),
            'official_value_total': str(sum(official, Decimal(0))),
            'official_value_count': len(official),
        },
        'districts': sorted(by_district.values(), key=lambda entry: (-entry['open'], -entry['total'], entry['name'])),
        'departments': _top(departments),
        'work_types': _top(work_types),
        'work_type_unclassified': unclassified,
        'closing_by_day': [{'date': day.isoformat(), 'count': closing.get(day.isoformat(), 0)} for day in horizon],
        'published_by_week': [{'week_start': week.isoformat(), 'count': published.get(week, 0)} for week in weeks],
        'notes': ['Counts are of notices listed by the sources TenderGuru reads, not of all tenders in West Bengal.',
                  'Money totals use official budgets only. Estimated and undisclosed budgets are counted, never added up.',
                  'Map markers sit at approximate district headquarters. No boundaries are drawn.'],
    }
