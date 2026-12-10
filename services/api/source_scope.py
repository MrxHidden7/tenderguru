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


def expand(specification, existing):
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
                    match = next((row for row in sources if endpoint and (
                        row.get('tender_listing_url') == endpoint or row.get('base_url') == endpoint or
                        (table == 1 and row.get('district') == item['name'] and
                         row.get('domain') == urlsplit(endpoint).netloc))), None)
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
                row.get('base_url'), row.get('tender_listing_url'))), None)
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
            paragraph['source_ids'].append(match['id'])
    return sources, requirements, prose


def report(sources, requirements, prose):
    by_id = {row['id']: row for row in sources}
    entries = []
    for requirement in requirements:
        linked = [by_id[key] for key in requirement['source_ids']]
        entries.append(requirement | {'status': 'validated' if linked and all(
            row['connector_status'] == 'integrated' for row in linked) else 'integration_required'})
    return {'document_rows': len(entries), 'requirements': entries,
            'additional_requirements': prose,
            'complete': False,
            'note': 'All document rows are tracked. Full coverage requires live connector validation '
                    'and reconciliation with current LGD and department directories.'}
