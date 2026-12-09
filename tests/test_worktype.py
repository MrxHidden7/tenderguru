import json
import os
import re
import tempfile
import unittest
from datetime import date
from unittest import mock

from fastapi.testclient import TestClient

from services.api import catalog, chat, import_bankura, registry, worktype
from services.api.main import app

PASSWORD = 'a test password for accounts'

# (title, description, expected primary slug or None, expected extra slugs) - real notice wording, checked by reading.
REAL = [
    ('Notice Invited Tender for construction of cc road at various places under Pandua Gram Panchayat', '', 'road-construction', []),
    ('Tender notice for potholes and patch repair in Haripal', 'Office of the Hooghly Zilla Parishad', 'road-construction', ['repair-and-maintenance']),
    ('Notice Inviting Online Tender No.: 89 for Repairing of road from Nandigram Janakinath Temple to Kandapasara Bazar', '', 'road-construction',
     ['repair-and-maintenance']),
    ('Notice Inviting Online Tender No.: 92 for Construction of drain with guard wall from Atattar to Neturia More', '', 'drainage', ['civil-construction']),
    ('Re-Tender Corrigendum Notice for the PMGSY bridge work.', 'Office of the Superintending Engineer P&RD', 'bridge-construction', ['road-construction']),
    ('E-Tenders are invited for the construction of a Su Swasthya Kendra at Santinagar', '', 'building-construction', []),
    ('Notice inviting e-Tender for various construction work under Panskura-I Panchayat Samity.', '', 'civil-construction', []),
    ('Notice Invited Tender for installation of a New DG Set and Supply a Inverter Battery at Model Fish Farm', '', 'electrical-works', []),
    ('Notice Invited Tender for Vendor selection supply of Medicine to Malda Medical College and Hospital', '', 'pharmaceuticals', ['goods-supply']),
    ('Selection of Private Partner for Establishment, Operation, Maintenance and Management of Pradhan Mantri Bhartiya Janaushadhi Kendra', '',
     'pharmaceuticals', []),
    ('Quotation Notice for Supply of Entomological Lab Equipments under Nandigram HD', '', 'laboratory-equipment', ['goods-supply']),
    ('Notice Inviting Quotation for Calibration of Medical Equipment at Haldia Sub-divisional Hospital Blood Centre', '', 'medical-equipment',
     ['repair-and-maintenance']),
    ('AOC for washing & drying of Linen from Gandhi Memorial Hospital, Kalyani, Nadia', '', 'hospital-services', []),
    ('E-tender notice 2nd Call for Cleaning and Housekeeping services from Gandhi Memorial Hospital', '', 'housekeeping', []),
    ('E-Tender for Security Services across Government Health Facilities under the Office of the CMOH, Nadia', '', 'security-services', []),
    ('Notice Invited Tender for hiring of vehicle on monthly basis for official purposes under Office of the District Magistrate', '', 'vehicle-hiring', []),
    ('NIQ for Hiring Commercial AC Motor Cab.', 'District Primary School Council', 'vehicle-hiring', []),
    ('Quotation Notice: Hiring of Hydraulic Loader (JCB/CAT) for Land Levelling at SHRDS, Krishnagar', '', 'vehicle-hiring', []),
    ('Office of the District Magistrate invites sealed quotations for arrangement of a SUV type vehicle for the official use', '', 'vehicle-hiring', []),
    ('Quotation for supply of stationery and office items', '', 'stationery', ['goods-supply']),
    ('Notice inviting e-Tender for Printing & supply of new year diaries, 2027', '', 'printing', ['goods-supply']),
    ('Storing-Cum-Carrying of Food Stuffs and other Articles for noted ICDS Project', '', 'transportation', ['food-supply']),
    ('Sealed quotations for use of Tractor with Cultivator, Rotavator & Disc Harrow for ploughing of field', '', 'agricultural-equipment', []),
    ('FSSAI-Approved Third-Party Auditing Agency under Eat Right Challenge', '', 'consultancy', []),
    ('On behalf of Nadia Zilla Parishad, the Secretary invites bids for e-Auction of Ramnagar Ferry Ghat for grant of lease', '', 'other', ['transportation']),
    ('Notice Inviting e-Tender cum e-Auction for Sale of Confiscated Vehicles', 'Raiganj Forest Division', 'other', []),
    ('Procurement of Music System of Contai SDH', '', 'goods-supply', []),
    # No statement of the work: the right answer is no label.
    ('Notice Inviting Tender from office of the Goalbari Gram Panchayat', 'Memo 190 /2026-27 Dated 28-11-2026', None, []),
    ('NOTICE INVITING e-TENDER from the Office of the CMOH, Bankura', 'Memo No. 6253', None, []),
    ('Executive Officer, Murarai-I Panchayet Samity', 'NIT No: 01/T/2026-27/MRR-I PS', None, []),
    ('NOTICE INVITING E-TENDER', 'OFFICE OF THE ASSISTANT DIRECTOR OF FISHERIES, K.N.C ROAD, MEEN BHAWAN, BARASAT', None, []),
    ('Setting up and managing Food Stall, Stationery Shop, Commercial Stall, Amusement Zone', '', 'facility-management', []),
]


def tender(title, description='', **extra):
    return {'id': 'w' + str(abs(hash((title, description)))), 'title': title, 'reference': description, 'district': 'Bankura',
            'department': 'Unclassified', 'opens': '2026-12-01', 'closes': '2026-12-30', 'documents': [],
            'document': 'https://cdn.s3waas.gov.in/a/1234567890.pdf', 'notice_type': 'Tender notice', 'source': 'x', 'checked': '2026-12-10'} | extra


class RuleTests(unittest.TestCase):
    def test_real_notices(self):
        wrong = []
        for title, description, primary, extra in REAL:
            result = worktype.classify(tender(title, description))
            got = result and result['primary']
            others = sorted(item['slug'] for item in result['items'][1:]) if result else []
            if got != primary or others != sorted(extra):
                wrong.append((title[:55], primary, got, others))
        self.assertEqual(wrong, [])

    def test_a_road_name_in_an_address_is_not_road_work(self):
        result = worktype.classify(tender('Notice', 'Office at K.N.C Road, Barasat'))
        self.assertIsNone(result)

    def test_work_beats_a_generic_mention_and_confidence_follows(self):
        result = worktype.classify(tender('Supply of medicine for the hospital'))
        self.assertEqual([(i['slug'], i['confidence']) for i in result['items']], [('pharmaceuticals', 'high'), ('goods-supply', 'medium')])

    def test_subcategories_come_from_the_registry_and_only_with_their_category(self):
        result = worktype.classify(tender('Repair of CC road'))
        self.assertEqual(result['items'][0]['subcategory'], 'Concrete road')
        self.assertEqual(worktype.classify(tender('Potholes repair'))['items'][0]['subcategory'], 'Road repair')
        self.assertNotIn('subcategory', worktype.classify(tender('Supply of medicine'))['items'][0])
        for slug, name, _ in worktype.SUBCATEGORIES:
            self.assertIn(name, registry.category_by_slug(slug)['subcategories'], (slug, name))

    def test_cancelling_patterns(self):
        self.assertEqual(worktype.classify(tender('Operation, maintenance and management of a canteen'))['items'][0]['slug'], 'facility-management')
        self.assertIsNone(next((i for i in (worktype.classify(tender('Operation, maintenance of site')) or {'items': []})['items']
                                if i['slug'] == 'repair-and-maintenance'), None))

    def test_matching_respects_word_boundaries(self):
        for text in ('Bridgewater lane', 'Drainpipe cover plate colour', 'Sewerless', 'Bannerjee house', 'Lanes and roadsides'):
            found = worktype.classify(tender(text))
            self.assertFalse(found and any(i['matched'] in ('bridge', 'drain', 'sewer', 'banner', 'lan') for i in found['items']), text)

    def test_every_rule_names_a_registered_category_and_compiles(self):
        slugs = {row['slug'] for row in registry.CATEGORIES}
        for slug, level, phrases, cancels in worktype.RULES:
            self.assertIn(slug, slugs)
            self.assertIn(level, (worktype.WORK, worktype.HINT))
            for pattern in phrases + cancels:
                re.compile(pattern)
                self.assertEqual(pattern, pattern.lower(), pattern)


class ApplyTests(unittest.TestCase):
    def test_operator_values_are_never_overwritten(self):
        basis = {'method': 'operator', 'by': 1, 'at': 'x'}
        row = tender('Construction of road', category='Furniture', categories=['furniture'], category_basis=basis)
        worktype.apply(row)
        self.assertEqual((row['category'], row['categories'], row['category_basis']), ('Furniture', ['furniture'], basis))

    def test_inferred_values_are_recomputed_and_cleared(self):
        row = tender('Construction of road from A to B')
        worktype.apply(row)
        self.assertEqual((row['category'], row['categories'], row['category_basis']['method']), ('Road construction', ['road-construction'], worktype.VERSION))
        row['title'] = 'General notice'
        worktype.apply(row)
        self.assertEqual((row['category'], row['categories']), ('Unclassified', []))
        self.assertNotIn('category_basis', row)


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db', 'ANTHROPIC_API_KEY': ''}))
        for target in ('services.api.catalog.today', 'services.api.main.today', 'services.api.chat.today'):
            self.enterContext(mock.patch(target, return_value=date(2026, 12, 10)))
        self.client = self.enterContext(TestClient(app))
        with catalog.connect() as db:
            self.road = worktype.apply(tender('Construction of CC road at Pandua'))
            self.drain = worktype.apply(tender('Construction of drain with slab at Kaliachak'))
            self.blank = worktype.apply(tender('Notice Inviting Tender from Gram Panchayat'))
            for row in (self.road, self.drain, self.blank):
                db.execute('INSERT INTO tenders VALUES (?,?)', (row['id'], json.dumps(row)))

    def stored(self, tender_id):
        with catalog.connect() as db:
            return json.loads(db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()[0])

    def ids(self, **params):
        return {t['id'] for t in self.client.get('/api/tenders', params=params).json()}


class StorageAndSearchTests(Base):
    def test_import_classifies_and_reimport_keeps_an_operator_choice(self):
        page = (b'<table><tr><th>Title</th><th>Description</th><th>Start Date</th><th>End Date</th><th>File</th></tr>'
                b'<tr><td>Tender for repair of CC road</td><td>Memo 1</td><td>09/12/2026</td><td>16/12/2026</td>'
                b'<td><a href="https://cdn.s3waas.gov.in/s3a/uploads/2026/12/2026120900011.pdf">PDF</a></td></tr></table>')
        with catalog.connect() as db:
            import_bankura.store_rows(db, import_bankura.parse(page, date(2026, 12, 10)))
        self.assertEqual(self.stored('2026120900011')['categories'], ['road-construction', 'repair-and-maintenance'])
        with catalog.connect() as db:
            row = self.stored('2026120900011') | {'category': 'Furniture', 'categories': ['furniture'],
                                                  'category_basis': {'method': 'operator', 'by': 1, 'at': 'x'}}
            db.execute('UPDATE tenders SET data=? WHERE id=?', (json.dumps(row), '2026120900011'))
            import_bankura.store_rows(db, import_bankura.parse(page, date(2026, 12, 11)))
        self.assertEqual(self.stored('2026120900011')['categories'], ['furniture'])

    def test_the_tenders_api_filters_by_work_type_name_or_slug(self):
        self.assertEqual(self.ids(category='Road construction') & {self.road['id'], self.drain['id']}, {self.road['id']})
        self.assertEqual(self.ids(category='road-construction') & {self.road['id'], self.drain['id']}, {self.road['id']})
        both = self.ids(category='road-construction, Drainage')
        self.assertTrue({self.road['id'], self.drain['id']} <= both)
        self.assertNotIn(self.blank['id'], both)
        self.assertEqual(self.ids(category='Not a work type'), set())

    def test_the_chat_tool_filters_validates_and_explains_the_basis(self):
        found = chat.search_tenders({'category': 'drainage'})
        self.assertEqual([r['id'] for r in found['records'] if r['id'] in {self.drain['id'], self.road['id']}], [self.drain['id']])
        self.assertEqual(found['records'][0]['work_types'], ['Drainage'])
        with self.assertRaises(chat.ToolError) as caught:
            chat.search_tenders({'category': 'spaceships'})
        self.assertIn('Candidates', str(caught.exception))
        stats = chat._statistics(chat._all_tenders())
        self.assertIn('lower bounds', stats['note'])
        self.assertIn(('Road construction', 1), stats['top_work_types'])
        self.assertIn('category', chat.TOOLS['search_tenders'][2]['properties'])


class AdminTests(Base):
    def setUp(self):
        super().setUp()
        self.client.post('/api/session/signup', json=dict(email='admin@example.test', password=PASSWORD))
        self.user = self.enterContext(TestClient(app))
        self.user.post('/api/session/signup', json=dict(email='user@example.test', password=PASSWORD))
        with catalog.connect() as db:
            db.execute("INSERT INTO admins SELECT id FROM users WHERE email='admin@example.test'")

    def test_operators_only(self):
        anonymous = self.enterContext(TestClient(app))
        for method, path, body in (('get', '/api/admin/work-types', None),
                                   ('put', '/api/admin/tenders/%s/work-type' % self.blank['id'], {'category': 'Drainage'})):
            for client, expected in ((anonymous, 401), (self.user, 403)):
                self.assertEqual(getattr(client, method)(path, **({'json': body} if body else {})).status_code, expected)

    def test_review_list_then_final_audited_override(self):
        body = self.client.get('/api/admin/work-types').json()
        self.assertIn(self.blank['id'], [r['id'] for r in body['review']])
        self.assertNotIn(self.road['id'], [r['id'] for r in body['review']])
        self.assertEqual(body['summary']['unclassified'], len(body['review']))
        path = '/api/admin/tenders/%s/work-type' % self.blank['id']
        self.assertEqual(self.client.put(path, json={'category': 'Not a thing'}).status_code, 422)
        self.assertEqual(self.client.put('/api/admin/tenders/nope/work-type', json={'category': 'Drainage'}).status_code, 404)
        response = self.client.put(path, json={'category': 'drainage'})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.stored(self.blank['id'])['category_basis']['method'], 'operator')
        with catalog.connect() as db:
            worktype.reclassify_all(db)
        self.assertEqual(self.stored(self.blank['id'])['categories'], ['drainage'])  # the rules do not undo it
        entry = self.client.get('/api/admin/audit').json()[0]
        self.assertEqual((entry['action'], entry['detail']['from'], entry['detail']['to']), ('work_type_set', 'Unclassified', 'Drainage'))
        self.assertIn(self.blank['id'], self.ids(category='Drainage'))

    def test_rerun_covers_both_classifiers(self):
        result = self.client.post('/api/admin/classification/rerun').json()
        self.assertIn('changed', result)
        self.assertIn('changed', result['work_types'])


if __name__ == '__main__':
    unittest.main()
