"""Trace the supplied source specification without treating seeds as integrations."""
import re
from urllib.parse import urlsplit

GROUPS = ['Primary procurement portals', 'Districts', 'State departments',
          'Local government directories', 'Municipal and urban bodies',
          'Municipalities by district', 'Power, industry and corporations',
          'Other state bodies and health', 'Universities',
          'Education, security and judiciary', 'Central infrastructure and defence',
          'Central PSUs and financial institutions', 'Research and institutions']
DOMAIN = re.compile(r'(?:https?://)?(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}(?:/[^\s,;()]*)?')


def urls(text):
    return list(dict.fromkeys('https://' + match.removeprefix('https://').removeprefix('http://').rstrip('.')
                             for match in DOMAIN.findall(text)))


def correct(row, endpoint, corrections):
    """Apply a live-check finding for a directory URL: a moved site, a hijacked domain or a gated portal."""
    moved = corrections.get('moved', {}).get(endpoint)
    if moved and row.get('base_url') == endpoint:
        row['listed_url'] = endpoint
        row['base_url'] = moved['url']
        row['domain'] = urlsplit(moved['url']).netloc
        row['correction'] = moved['evidence']
    blocked = corrections.get('blocked', {}).get(endpoint)
    if blocked:
        row['access_state'] = blocked['state']
        row['access_note'] = blocked['evidence']
        if blocked['state'] == 'compromised_domain':
            row['connector_status'] = 'disabled'


def expand(specification, existing, corrections=None):
    corrections = corrections or {}
    sources = list(existing)
    requirements = []
    for table, rows in enumerate(specification['tables']):
        for index, item in enumerate(rows):
            requirement_id = f'directory-{table}-{index}'
            candidates = urls(item['route']) if table != 5 else []
            # Municipality rows contain names, not website URLs. Keep each authority discoverable.
            names = [name.strip() for name in item['route'].split(',')] if table == 5 else [item['name']]
            linked = []
            for number, name in enumerate(names):
                endpoints = candidates or [None]
                for endpoint_index, endpoint in enumerate(endpoints):
                    current = corrections.get('moved', {}).get(endpoint, {}).get('url', endpoint)
                    match = next((row for row in sources if endpoint and (
                        endpoint in (row.get('tender_listing_url'), row.get('base_url'), row.get('listed_url')) or
                        (table == 1 and row.get('district') == item['name'] and
                         row.get('domain') == urlsplit(current).netloc))), None)
                    if match is None:
                        match = {
                            'id': f'scope-{table}-{index}-{number}-{endpoint_index}',
                            'name': name, 'domain': urlsplit(endpoint).netloc if endpoint else None,
                            'base_url': endpoint, 'tender_listing_url': None,
                            'government_type': 'Central' if table in (10, 11, 12) else 'State',
                            'access_method': 'to_be_verified', 'captcha': 'to_be_verified',
                            'polling_minutes': 60, 'connector_status': 'not_integrated',
                            'validation': 'Unverified seed from supplied source directory',
                            'coverage': 'none', 'source_group': GROUPS[table],
                            'scope_district': item['name'] if table in (1, 5) else None,
                            'discovery_route': item['route'],
                            'requirement_id': requirement_id,
                        }
                        sources.append(match)
                    if endpoint:
                        correct(match, endpoint, corrections)
                    linked.append(match['id'])
            requirements.append({'id': requirement_id, 'group': GROUPS[table],
                                 **item, 'source_ids': list(dict.fromkeys(linked))})
    # The prose explicitly requires dynamic LGD reconciliation and subordinate units;
    # do not silently discard it or claim a finite seed directory exhausts that scope.
    prose = [{'id': f'paragraph-{index}', 'text': text, 'status': 'review_required'}
             for index, text in enumerate(specification['paragraphs'])]
    for paragraph in prose:
        paragraph['source_ids'] = []
        for number, endpoint in enumerate(urls(paragraph['text'])):
            match = next((row for row in sources if endpoint in (
                row.get('base_url'), row.get('tender_listing_url'), row.get('listed_url'))), None)
            if match is None:
                match = {'id': paragraph['id'] + f'-url-{number}',
                         'name': urlsplit(endpoint).netloc, 'domain': urlsplit(endpoint).netloc,
                         'base_url': endpoint, 'tender_listing_url': None,
                         'government_type': 'Unclassified', 'access_method': 'to_be_verified',
                         'captcha': 'to_be_verified', 'polling_minutes': 60,
                         'connector_status': 'not_integrated',
                         'validation': 'Unverified supporting or discovery URL in supplied document',
                         'coverage': 'none', 'source_group': 'Supporting and discovery references',
                         'requirement_id': paragraph['id']}
                sources.append(match)
            correct(match, endpoint, corrections)
            paragraph['source_ids'].append(match['id'])
    return sources, requirements, prose


def status(linked):
    states = {row['connector_status'] for row in linked}
    if linked and states == {'integrated'}:
        return 'validated'
    if linked and states <= {'integrated', 'connector_available'}:
        return 'collecting'  # a connector runs every hour; not yet watched long enough to call it validated
    return 'integration_required'


def report(sources, requirements, prose, checks=None):
    by_id = {row['id']: row for row in sources}
    results = (checks or {}).get('results', {})
    entries = []
    for requirement in requirements:
        linked = [by_id[key] for key in requirement['source_ids']]
        found = [dict(url=url, **results[url]) for url in urls(requirement['route']) if url in results]
        entries.append(requirement | {'status': status(linked), 'checks': found})
    return {'document_rows': len(entries), 'requirements': entries,
            'additional_requirements': prose,
            'complete': False,
            'checked': (checks or {}).get('checked'),
            'check_summary': (checks or {}).get('summary', {}),
            'note': 'All document rows are tracked. Full coverage requires live connector validation '
                    'and reconciliation with current LGD and department directories.'}
