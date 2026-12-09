"""Infer a tender's department from the wording of its notice, and say why.

District listings do not publish a department, so it is inferred from who issues the notice and what it names.
Evidence has two levels: OFFICE (the issuing office itself, for example "Gram Panchayat" or "CMOH": high confidence)
and SUBJECT (a scheme, institution or asset that belongs to one department: medium confidence). Wording that only hints
at a department is ignored. If two departments match equally strongly nothing is assigned, because a wrong department
silently hides a tender from the people who filter by it.

A department already set by the source or by an operator is never overwritten. Everything inferred records the matched
phrase and the rules version, so it can be redone when the rules improve.
"""
import argparse
import json
import re

from .catalog import connect, initialize
from .registry import DEPARTMENT_NAMES

VERSION = 'rules-1'
OFFICE, SUBJECT = 'office', 'subject'
CONFIDENCE = {OFFICE: 'high', SUBJECT: 'medium'}

# (department, level, [regex phrases], [regex that cancel the match])
RULES = [
    ('Panchayats and Rural Development', OFFICE, [r'gram panchay[ae]t', r'panchay[ae]t sam[iy]t[iy]', r'zilla parishad',
                                                  r'block development officer', r'\bb\.?d\.?o\b', r'\bp ?& ?r\.?d\b',
                                                  r'panchayats? (and|&) rural development'], []),
    ('Panchayats and Rural Development', SUBJECT, [r'vb[- ]?g[- ]?ram[- ]?g', r'\bvbgramg\b', r'\bmgnrega\b',
                                                   r'\bdevelopment block\b', r'\bdev\.? block\b'], []),
    ('Health and Family Welfare', OFFICE, [r'\bc\.?m\.?o\.?h\b', r'\bbmoh\b', r'chief medical officer', r'block medical officer',
                                           r'\bbphc\b', r'district hospital', r'sub[- ]?divisional hospital', r'medical college',
                                           r'health (centre|center)', r'primary health', r'\bdhfws\b', r'health district', r'\bd\.?h ?& ?f\.?w'], []),
    ('Health and Family Welfare', SUBJECT, [r'\bhospital\b', r'\bnvbdcp\b', r'vaccine', r'national health mission',
                                            r'\bnhm\b', r'\bntep\b', r'tb mukt', r'entomological', r'health (and family welfare|department)', r'department of health'], []),
    ('Urban Development and Municipal Affairs', OFFICE, [r'\bmunicipality\b', r'municipal corporation',
                                                         r'haldia development authority', r'development authority'], []),
    ('Urban Development and Municipal Affairs', SUBJECT, [r'urban local bod(y|ies)', r'\bulb\b', r'\bhda\b'], []),
    ('Public Works', OFFICE, [r'public works (\(roads\) )?(department|directorate)', r'public works \(roads\)'], []),
    ('Public Works', SUBJECT, [r'\bp\.?w\.?d\b'], [r'disab', r'persons? with']),
    ('Public Health Engineering', OFFICE, [r'public health engineering', r'\bphed\b', r'\bphe (directorate|department|division)\b'], []),
    ('Public Health Engineering', SUBJECT, [r'piped water supply', r'arsenic', r'water treatment plant'], []),
    ('Irrigation and Waterways', OFFICE, [r'irrigation (and|&) waterways', r'\bi ?& ?w directorate\b'], []),
    ('Irrigation and Waterways', SUBJECT, [r'\birrigation\b', r'\bembankment\b'], []),
    ('School Education', OFFICE, [r'school education', r'sarva shiksha', r'mid[- ]?day meal', r'inspector of schools'], []),
    ('Higher Education', OFFICE, [r'\buniversity\b', r'higher education'], []),
    ('Higher Education', SUBJECT, [r'\bcollege\b'], []),
    ('Technical Education, Training and Skill Development', OFFICE, [r'\bpolytechnic\b', r'skill development', r'technical education', r'industrial training institute'], []),
    ('Women and Child Development and Social Welfare', OFFICE, [r'\bicds\b', r'\bcdpo\b', r'child development project officer',
                                                                r'\banganwadi\b'], []),
    ('Women and Child Development and Social Welfare', SUBJECT, [r'social welfare'], []),
    ('Food and Supplies', OFFICE, [r'food (and|&) supplies', r'\(f ?& ?s\)', r'fair price shop'], []),
    ('Food and Supplies', SUBJECT, [r'\bration\b', r'paddy procurement'], []),
    ('Agricultural Marketing', OFFICE, [r'agricultural marketing', r'regulated market', r'krishak bazar'], []),
    ('Agriculture', OFFICE, [r'agriculture department', r'directorate of agriculture', r'director of agriculture', r'\bkrishi\b'], []),
    ('Agriculture', SUBJECT, [r'\bagriculture\b', r'fertili[sz]er'], []),
    ('Food Processing Industries and Horticulture', SUBJECT, [r'\bhorticulture\b', r'\bshrds\b'], []),
    ('Animal Resources Development', OFFICE, [r'animal resources', r'\bveterinary\b', r'\blivestock\b'], []),
    ('Fisheries', OFFICE, [r'\bfisher(y|ies)\b', r'fish farm'], []),
    ('Forests', OFFICE, [r'forest (division|range|department)', r'divisional forest officer', r'\bdfo\b'], []),
    ('Home and Hill Affairs', OFFICE, [r'superintendent of police', r'police station', r'police line', r'commissionerate of police',
                                       r'home (and|&) hill'], []),
    ('Correctional Administration', OFFICE, [r'correctional', r'\bjail\b'], []),
    ('Fire and Emergency Services', OFFICE, [r'fire (and|&) emergency', r'fire station', r'fire service'], []),
    ('Transport', OFFICE, [r'regional transport', r'\brto\b', r'transport department', r'motor vehicles? department'], []),
    ('Tourism', OFFICE, [r'\btourism\b'], []),
    ('Power', OFFICE, [r'\bwbsedcl\b', r'\bwbsetcl\b', r'power department'], []),
    ('Non-Conventional and Renewable Energy Sources', OFFICE, [r'renewable energy', r'\bwbreda\b'], []),
    ('Disaster Management and Civil Defence', OFFICE, [r'disaster management', r'civil defen[cs]e'], []),
    ('Tribal Development', OFFICE, [r'tribal development', r'\bitdp\b'], []),
    ('Backward Classes Welfare', OFFICE, [r'backward classes'], []),
    ('Backward Classes Welfare', SUBJECT, [r'\bpm[- ]?ajay\b'], []),
    ('Minority Affairs and Madrasah Education', OFFICE, [r'minority affairs', r'\bmadrasa(h)?\b'], []),
    ('Labour', OFFICE, [r'labour department', r'employment exchange'], []),
    ('Land and Land Reforms and Refugee Relief and Rehabilitation', OFFICE, [r'\bbl ?& ?lro\b', r'land reforms',
                                                                           r'land (and|&) land reforms'], []),
    ('Housing', OFFICE, [r'housing department', r'housing board', r'\bwbhidco\b'], []),
    ('Sundarban Affairs', OFFICE, [r'sundarban'], []),
    ('North Bengal Development', OFFICE, [r'north bengal development'], []),
    ('Paschimanchal Unnayan Affairs', OFFICE, [r'paschimanchal'], []),
    ('Information and Cultural Affairs', OFFICE, [r'information (and|&) cultural'], []),
    ('Information Technology and Electronics', OFFICE, [r'\bwebel\b', r'information technology (and|&) electronics'], []),
    ('Youth Services and Sports', OFFICE, [r'youth services'], []),
    ('Youth Services and Sports', SUBJECT, [r'\bstadium\b'], []),
    ('Judicial', OFFICE, [r'district (and|&) sessions judge', r'distr?ict judge', r'civil judge'], []),
    ('Environment', OFFICE, [r'pollution control'], []),
    ('Consumer Affairs', OFFICE, [r'consumer affairs'], []),
    ('Co-operation', SUBJECT, [r'co-?operative (society|bank)'], []),
    ('Micro, Small and Medium Enterprises and Textiles', OFFICE, [r'\bhandloom\b', r'\btextiles?\b'], []),
    ('Water Resources Investigation and Development', OFFICE, [r'water resources investigation', r'\bwridd\b'], []),
    ('Planning and Statistics', OFFICE, [r'planning (and|&) statistics'], []),
    ('Mass Education Extension and Library Services', OFFICE, [r'mass education', r'public library', r'district library'], []),
]
COMPILED = [(dept, level, [re.compile(p) for p in phrases], [re.compile(p) for p in cancels])
            for dept, level, phrases, cancels in RULES]


def _text(row):
    return ' '.join(str(row.get(key) or '') for key in ('title', 'reference')).casefold()


def candidates(row):
    """Every department with matching evidence: [{'department', 'level', 'matched'}], strongest first."""
    text = _text(row)
    found = {}
    for dept, level, phrases, cancels in COMPILED:
        if any(c.search(text) for c in cancels):
            continue
        for phrase in phrases:
            hit = phrase.search(text)
            if hit:
                best = found.get(dept)
                if best is None or (level == OFFICE and best['level'] == SUBJECT):
                    found[dept] = {'department': dept, 'level': level, 'matched': hit.group(0)}
                break
    return sorted(found.values(), key=lambda item: (item['level'] != OFFICE, item['department']))


def classify(row):
    """Return {'department', 'confidence', 'matched', 'method'} or None when the evidence is missing or tied."""
    found = candidates(row)
    if not found:
        return None
    top = [item for item in found if item['level'] == found[0]['level']]
    if len(top) != 1:
        return None
    item = top[0]
    return {'department': item['department'], 'confidence': CONFIDENCE[item['level']], 'matched': item['matched'], 'method': VERSION}


def inferred(row):
    return str((row.get('department_basis') or {}).get('method', '')).startswith('rules-')


def locked(row):
    """True when the department came from the source or an operator and must not be overwritten."""
    return row.get('department') not in (None, '', 'Unclassified') and not inferred(row)


def apply(row):
    """Set or clear the inferred department on a tender dict, leaving source and operator values alone."""
    if locked(row):
        return row
    result = classify(row)
    if result:
        row['department'] = result['department']
        row['department_basis'] = {key: result[key] for key in ('method', 'confidence', 'matched')}
    else:
        row['department'] = 'Unclassified'
        row.pop('department_basis', None)
    return row


def reclassify_all(db):
    """Re-run the rules over every tender that is unclassified or inferred. Returns a summary."""
    changed = 0
    for tender_id, data in db.execute('SELECT id,data FROM tenders').fetchall():
        row = json.loads(data)
        before = (row.get('department'), row.get('department_basis'))
        apply(row)
        if (row.get('department'), row.get('department_basis')) != before:
            db.execute('UPDATE tenders SET data=? WHERE id=?', (json.dumps(row), tender_id))
            changed += 1
    return summary(db) | {'changed': changed}


def summary(db):
    counts = {'total': 0, 'source_or_operator': 0, 'document_read': 0, 'inferred_high': 0, 'inferred_medium': 0, 'unclassified': 0}
    for (data,) in db.execute('SELECT data FROM tenders'):
        row = json.loads(data)
        counts['total'] += 1
        if row.get('department') in (None, '', 'Unclassified'):
            counts['unclassified'] += 1
        elif str((row.get('department_basis') or {}).get('method', '')).startswith('ai-read-'):
            counts['document_read'] += 1
        elif inferred(row):
            counts['inferred_' + row['department_basis']['confidence']] += 1
        else:
            counts['source_or_operator'] += 1
    return counts


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.parse_args()
    initialize()
    with connect() as db:
        print(json.dumps(reclassify_all(db), indent=2))


if __name__ == '__main__':
    main()
