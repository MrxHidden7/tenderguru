"""Registries: districts (with aliases), departments, work categories, sources."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HIERARCHY = ['Government Type', 'Department', 'Directorate', 'Organization', 'Region',
             'Circle', 'Division', 'Subdivision', 'Section', 'Procurement Authority']
CONNECTOR_STATUSES = {'not_integrated', 'connector_available', 'integrated', 'disabled'}


def _load(name):
    return json.loads((ROOT / 'data' / name).read_text(encoding='utf-8'))


def normalize(text):
    return re.sub(r'[^a-z0-9]+', ' ', (text or '').lower()).strip()


DISTRICT_REGISTRY = _load('districts.json')
CATEGORIES = _load('categories.json')
from .source_scope import expand, report

SOURCES, SOURCE_REQUIREMENTS, ADDITIONAL_SOURCE_REQUIREMENTS = expand(
    _load('source_requirements.json'), _load('source_registry.json'), _load('source_corrections.json'))
SOURCE_ROUTES = _load('source_routes.json')['routes']
for _source in SOURCES:
    if _source['id'] in {'scope-0-3-0-0','scope-0-4-0-0'}:
        _source['collection_scope'] = 'primary_portal_alias'
    _route = SOURCE_ROUTES.get(_source['id'])
    if _route and not _source.get('access_state'):
        from urllib.parse import urlsplit as _urlsplit
        _current = _source.get('base_url') or _source.get('tender_listing_url')
        if (_current and _urlsplit(_route['url']).scheme == 'https'
                and _urlsplit(_route['url']).hostname.removeprefix('www.') == _urlsplit(_current).hostname.removeprefix('www.')):
            _source['tender_listing_url'] = _route['url']
            _source['publication_route'] = _route
            if _route.get('max_listing_bytes'):
                _source['max_listing_bytes'] = _route['max_listing_bytes']
SOURCE_CHECKS = _load('source_check.json')
DEPARTMENT_NAMES = _load('departments.json')

# Full search restrictions do not describe the public latest panels. Dedicated
# collectors handle these panels; neither publisher is marked fully integrated.
for _source in SOURCES:
    _portal_url = {'wb-eprocurement':'https://wbtenders.gov.in/',
                   'cppp':'https://eprocure.gov.in/nggepnic/',
                   'gem-bidplus':'https://bidplus.gem.gov.in/all-bids'}.get(_source['id'])
    if _portal_url:
        _source['tender_listing_url'] = _portal_url
        _source['polling_minutes'] = 60
        _source['collection_scope'] = 'public_latest_only' if _source['id'] != 'gem-bidplus' else 'gem_public_bids'
        if _source['id'] != 'gem-bidplus':
            _source.pop('access_state', None)
            _source.pop('access_note', None)
            _source['connector_status'] = 'not_integrated'
            _source['validation'] = 'Dedicated public latest-panel candidate; backend live acceptance pending'
            _source['coverage'] = 'partial'
            _source['access_restrictions'] = 'Full search and document downloads may require human verification'

_DISTRICT_LOOKUP = {}
for _row in DISTRICT_REGISTRY:
    for _name in [_row['name'], *_row['aliases']]:
        _DISTRICT_LOOKUP[normalize(_name)] = _row['name']
_DEPARTMENT_LOOKUP = {normalize(name): name for name in DEPARTMENT_NAMES}


def resolve_district(text):
    """Return the canonical district name for a name or alias, else None."""
    return _DISTRICT_LOOKUP.get(normalize(text))


def find_districts(text):
    """Return canonical districts mentioned in free text, in registry order."""
    padded = ' ' + normalize(text) + ' '
    return sorted({canon for key, canon in _DISTRICT_LOOKUP.items() if ' ' + key + ' ' in padded})


def resolve_department(text):
    """Return the canonical department for an exact (normalised) name, else None."""
    return _DEPARTMENT_LOOKUP.get(normalize(text))


def resolve_category(text):
    """Return the category row for a slug or exact (normalised) name, else None."""
    key = normalize(text)
    return next((row for row in CATEGORIES if normalize(row['slug']) == key or normalize(row['name']) == key), None)


def category_by_slug(slug):
    return next((row for row in CATEGORIES if row['slug'] == slug), None)


def validate_sources():
    """Return a list of problems with the source registry (empty when valid)."""
    problems, seen = [], set()
    for row in SOURCES:
        if row['id'] in seen:
            problems.append('duplicate id ' + row['id'])
        seen.add(row['id'])
        if row['connector_status'] not in CONNECTOR_STATUSES:
            problems.append(row['id'] + ': bad connector_status')
        if row['connector_status'] == 'integrated' and row.get('validation') in (None, '', 'none'):
            problems.append(row['id'] + ': marked integrated without validation')
    return problems


def coverage_summary():
    counts = {}
    for row in SOURCES:
        counts[row['connector_status']] = counts.get(row['connector_status'], 0) + 1
    return {'sources': len(SOURCES), 'by_status': counts,
            'document_requirements': len(SOURCE_REQUIREMENTS),
            'note': 'A source counts as integrated only after its connector is validated against live data. '
                    'Listing a source does not mean its tenders are collected.'}


def source_coverage():
    return report(SOURCES, SOURCE_REQUIREMENTS, ADDITIONAL_SOURCE_REQUIREMENTS, SOURCE_CHECKS)
