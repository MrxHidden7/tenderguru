"""Infer the kind of work a tender is for (road, drainage, medicines, vehicle hire ...) from its notice text.

Only about four in ten district notices say what the work is; the rest just say "Notice Inviting Tender" and keep the
details in the PDF. Those stay unclassified here (document analysis is the way to learn their work type), because
guessing would put tenders in the wrong search results.

A notice can cover several kinds of work, so every category with evidence is kept, with a primary one (the first by
evidence level, then by the order of RULES, which lists specific work before generic work). Two evidence levels:
WORK is the thing being built, bought or hired ("construction of road", "supply of medicine", high confidence);
HINT is a related mention or a generic "supply of" (medium confidence).

A category set by an operator is never overwritten. Everything inferred records the matched phrase and rules version.
"""
import argparse
import json
import re

from .catalog import connect, initialize
from .registry import CATEGORIES, category_by_slug

VERSION = 'rules-1'
WORK, HINT = 'work', 'hint'
CONFIDENCE = {WORK: 'high', HINT: 'medium'}
ROAD_VERBS = r'(construction|repair|repairing|widening|resurfacing|re-?carpeting|improvement|strengthening|maintenance)'

# (category slug, level, [regex phrases], [regex that cancel the match]); text is lower-cased first.
RULES = [
    # Sales and leases are not procurement; listing them first makes them the primary label (a ferry-ghat lease is not transport).
    ('other', WORK, [r'\be-?auction\b', r'\bauction of\b', r'\bsale of\b', r'\blease\b', r'\blicen[cs]eeship\b', r'license of'], []),
    ('bridge-construction', WORK, [r'\bbridges?\b', r'\bculverts?\b'], []),
    ('road-construction', WORK, [r'\b(c\.?c\.?|concrete|black ?top|bituminous|b\.?t\.?|brick|paver)\s+roads?\b', r'\bpotholes?\b',
                                 r'\bpatch (work|repair)', r'\bpmgsy\b', r'\broads? (construction|repair|work|widening)',
                                 ROAD_VERBS + r'\b[^.;]{0,40}\broads?\b'], []),
    ('road-construction', HINT, [r'\bpavement\b', r'\bicb\b'], []),
    ('building-construction', WORK, [r'construction of (a |an |new )?(\w+ ){0,3}(building|school|hostel|kendra|health (centre|center)|anganwadi|toilet|market)',
                                     r'\bnew building\b'], []),
    ('drainage', WORK, [r'\bdrain(age|s)?\b'], []),
    ('sewerage', WORK, [r'\bsewer(age)?\b', r'\bsewage\b', r'\bseptic\b'], []),
    ('pipeline-works', WORK, [r'\bpipelines?\b', r'\bpipe laying\b'], []),
    ('water-supply', WORK, [r'water supply', r'\btube ?wells?\b', r'water treatment', r'drinking water', r'\bpump house\b'], []),
    ('irrigation', WORK, [r'\bcanals?\b', r'\bembankment\b'], []),
    ('irrigation', HINT, [r'\birrigation\b'], []),
    ('solar-energy', WORK, [r'\bsolar\b'], []),
    ('renewable-energy', WORK, [r'renewable energy'], []),
    ('electrical-works', WORK, [r'\belectrical\b', r'\bwiring\b', r'\bsubstation\b', r'street ?lights?', r'\bdg set\b', r'\binverter\b',
                                r'\btransformers?\b'], []),
    ('mechanical-works', WORK, [r'\bhvac\b', r'air[- ]condition(er|ers|ing)', r'\belevators?\b'], []),
    ('laboratory-equipment', WORK, [r'laborator(y|ies) equipments?', r'\blab equipments?', r'entomological'], []),
    ('medical-equipment', WORK, [r'medical equipments?', r'\bx-?ray\b', r'\bventilators?\b', r'\bultrasound\b', r'\becg\b', r'\bsurgical\b',
                                 r'oxygen (concentrator|cylinder)'], []),
    ('pharmaceuticals', WORK, [r'\bjanaushadhi\b', r'\bmedicines?\b', r'\bdrugs?\b', r'\bpharmaceuticals?\b', r'\bvaccines?\b'], [r'vaccine (van|carrier)', r'drug (peddler|abuse)']),
    ('pharmaceuticals', HINT, [r'insecticide', r'larvicide', r'deltamethrin'], []),
    ('hospital-services', WORK, [r'\blinen\b', r'\bdietary\b', r'diet supply', r'cooked diet', r'\bambulances?\b', r'\binpatients?\b'], []),
    ('cctv', WORK, [r'\bcctv\b', r'surveillance camera'], []),
    ('networking', WORK, [r'\bwi-?fi\b', r'\blan\b', r'optical fib(er|re)', r'\brouters?\b', r'network(ing)? (equipment|cabling)'], []),
    ('computer-hardware', WORK, [r'\bcomputers?\b', r'\blaptops?\b', r'\bdesktops?\b', r'\bprinters?\b', r'\bscanners?\b', r'\bups\b'], []),
    ('it-and-software', WORK, [r'\bsoftware\b', r'\bwebsite\b', r'web portal', r'\bgis\b', r'digiti[sz]ation'], []),
    ('security-services', WORK, [r'security (services?|guards?|personnel|agency)'], []),
    ('housekeeping', WORK, [r'housekeeping', r'cleaning (services?|material)', r'\bsweeping\b', r'janitorial'], []),
    ('manpower-supply', WORK, [r'\bmanpower\b', r'data entry operators?', r'outsourc(ed|ing) (staff|personnel)', r'engagement of (staff|workers|dei)'], []),
    ('facility-management', WORK, [r'facility management', r'\bcanteen\b', r'\b(tea|food) stall\b'], []),
    ('vehicle-hiring', WORK, [r'hiring of (a |the )?(\w+ ){0,3}(vehicles?|cabs?|cars?|suv|bolero|bus|truck|tractor|loader|jcb)',
                              r'vehicles? on hire', r'arrangement of (a |an |the )?(\w+ ){0,3}vehicles?', r'\bcommercial ac motor cab\b', r'monthly hiring charges', r'hydraulic loader'], []),
    ('vehicle-hiring', HINT, [r'supply of (\w+ )?vehicles?'], []),
    ('transportation', WORK, [r'\bcarrying\b', r'transportation', r'\bcarriage\b', r'\bferry\b'], []),
    ('printing', WORK, [r'\bprinting\b', r'\bflex\b', r'\bbanners?\b', r'\bhoardings?\b', r'\bbrochures?\b', r'\bdiaries\b'], []),
    ('stationery', WORK, [r'\bstationer(y|s)\b', r'\bstationary\b', r'ribbon cartridges?'], [r'stationery shop']),
    ('furniture', WORK, [r'\bfurniture\b', r'\balmirahs?\b', r'\bcupboards?\b'], []),
    ('food-supply', WORK, [r'food ?stuffs?', r'food items?', r'supply of food', r'\bcatering\b', r'\btiffin\b', r'\bgrocery\b'], []),
    ('agricultural-equipment', WORK, [r'\btractors?\b', r'\brotavators?\b', r'\bcultivators?\b', r'\bharrows?\b', r'power tillers?',
                                      r'straw management', r'crop residue', r'\bharvesters?\b', r'agricultural (equipment|implements?|machinery)'], []),
    ('consultancy', WORK, [r'\bconsultan(cy|t|ts)\b', r'detailed project report', r'third[- ]party (audit|inspection)',
                           r'\bfeasibility\b'], []),
    ('engineering-services', WORK, [r'engineering services', r'project management consultancy', r'\bpmc\b'], []),
    ('industrial-equipment', WORK, [r'\bboilers?\b', r'\bcompressors?\b', r'\bcrushers?\b'], []),
    ('civil-construction', WORK, [r'civil works?', r'\bconstruction works?\b', r'boundary wall', r'\bearth ?work\b', r'retaining wall',
                                  r'guard wall', r'\brenovation\b'], []),
    ('repair-and-maintenance', WORK, [r'\brepair(s|ing)?\b', r'\bcalibration\b', r'\bservicing\b'], []),
    ('repair-and-maintenance', HINT, [r'\bmaintenance\b'], [r'operation,? maintenance']),
    ('goods-supply', HINT, [r'\bsupply (of|and)\b', r'\bsupplying\b', r'\bprocurement of\b', r'\bpurchase of\b'], []),
]
# (category slug, subcategory name, phrase) - the subcategory is only added when the category already matched.
SUBCATEGORIES = [
    ('road-construction', 'Concrete road', r'\b(c\.?c\.?|concrete|icb)\b'),
    ('road-construction', 'Black-top road', r'black ?top|bituminous|\bb\.?t\.? road'),
    ('road-construction', 'Road repair', r'repair|pothole|patch'),
    ('bridge-construction', 'Culvert', r'\bculverts?\b'),
    ('bridge-construction', 'Bridge repair', r'repair'),
    ('electrical-works', 'Street lighting', r'street ?lights?'),
    ('electrical-works', 'Substation', r'\bsubstation\b'),
    ('electrical-works', 'Wiring', r'\bwiring\b'),
    ('irrigation', 'Embankment', r'\bembankment\b'),
    ('irrigation', 'Canal', r'\bcanals?\b'),
    ('civil-construction', 'Boundary wall', r'boundary wall'),
    ('civil-construction', 'Earthwork', r'earth ?work'),
    ('civil-construction', 'Renovation', r'\brenovation\b'),
    ('water-supply', 'Tube well', r'tube ?wells?'),
    ('water-supply', 'Water treatment plant', r'water treatment'),
    ('building-construction', 'School building', r'school'),
    ('building-construction', 'Hospital building', r'hospital|health (centre|center)|kendra'),
]
COMPILED = [(slug, level, [re.compile(p) for p in phrases], [re.compile(p) for p in cancels]) for slug, level, phrases, cancels in RULES]
SUB_COMPILED = [(slug, name, re.compile(p)) for slug, name, p in SUBCATEGORIES]
ORDER = {}
for _index, (_slug, *_rest) in enumerate(RULES):
    ORDER.setdefault(_slug, _index)


def _text(row):
    return ' '.join(str(row.get(key) or '') for key in ('title', 'reference')).casefold()


def classify(row):
    """Return {'primary', 'items': [{'slug','confidence','matched','subcategory'?}]} (strongest first) or None."""
    text = _text(row)
    found = {}
    for slug, level, phrases, cancels in COMPILED:
        if any(c.search(text) for c in cancels):
            continue
        for phrase in phrases:
            hit = phrase.search(text)
            if hit:
                best = found.get(slug)
                if best is None or (level == WORK and best['level'] == HINT):
                    found[slug] = {'slug': slug, 'level': level, 'matched': hit.group(0)}
                break
    if not found:
        return None
    ranked = sorted(found.values(), key=lambda item: (item['level'] != WORK, ORDER[item['slug']]))
    items = []
    for item in ranked:
        entry = {'slug': item['slug'], 'confidence': CONFIDENCE[item['level']], 'matched': item['matched']}
        sub = next((name for slug, name, pattern in SUB_COMPILED if slug == item['slug'] and pattern.search(text)), None)
        if sub:
            entry['subcategory'] = sub
        items.append(entry)
    return {'primary': items[0]['slug'], 'items': items}


def inferred(row):
    return str((row.get('category_basis') or {}).get('method', '')).startswith('rules-')


def locked(row):
    return row.get('category') not in (None, '', 'Unclassified') and not inferred(row)


def apply(row):
    """Set or clear the inferred work type on a tender dict, leaving operator values alone."""
    if locked(row):
        return row
    result = classify(row)
    if result:
        row['category'] = category_by_slug(result['primary'])['name']
        row['categories'] = [item['slug'] for item in result['items']]
        row['category_basis'] = {'method': VERSION, 'items': result['items']}
    else:
        row['category'] = 'Unclassified'
        row['categories'] = []
        row.pop('category_basis', None)
    return row


def reclassify_all(db):
    changed = 0
    for tender_id, data in db.execute('SELECT id,data FROM tenders').fetchall():
        row = json.loads(data)
        before = (row.get('category'), row.get('categories'), row.get('category_basis'))
        apply(row)
        if (row.get('category'), row.get('categories'), row.get('category_basis')) != before:
            db.execute('UPDATE tenders SET data=? WHERE id=?', (json.dumps(row), tender_id))
            changed += 1
    return summary(db) | {'changed': changed}


def summary(db):
    counts = {'total': 0, 'operator': 0, 'document_read': 0, 'inferred_high': 0, 'inferred_medium': 0, 'unclassified': 0}
    for (data,) in db.execute('SELECT data FROM tenders'):
        row = json.loads(data)
        counts['total'] += 1
        if row.get('category') in (None, '', 'Unclassified'):
            counts['unclassified'] += 1
        elif str((row.get('category_basis') or {}).get('method', '')).startswith('ai-read-'):
            counts['document_read'] += 1
        elif inferred(row):
            counts['inferred_' + row['category_basis']['items'][0]['confidence']] += 1
        else:
            counts['operator'] += 1
    return counts


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    initialize()
    with connect() as db:
        print(json.dumps(reclassify_all(db), indent=2))


if __name__ == '__main__':
    main()
