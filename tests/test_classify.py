import json
import os
import re
import tempfile
import unittest
from datetime import date
from unittest import mock

from fastapi.testclient import TestClient

from services.api import ai, catalog, classify, import_bankura, registry
from services.api.main import app

PASSWORD = 'a test password for accounts'
PRD = 'Panchayats and Rural Development'
HEALTH = 'Health and Family Welfare'

# (title, description, expected department or None) - real wording from district notices, checked by reading them.
REAL = [
    ('Notice Inviting e-Tender :: Sandhipur Gram Panchayat', 'Download attachment for details', PRD),
    ('Notice Inviting e-Tender from Office of the Hirbandh Panchayat Samiti', 'NIeT No.- 04', PRD),
    ('Executive Officer, Murarai-I Panchayet Samity', 'NIT No: 01/T/2026-27/MRR-I PS', PRD),
    ('Notice Inviting Tender from B.D.O BANKURA I DEV. BLOCK', '', PRD),
    ('Tender notice for potholes and patch repair in Haripal', 'Office of the Hooghly Zilla Parishad Hooghly', PRD),
    ('Expression of Interest for engagement of Sanghha/SHG for operation of Staff Canteen', 'Project Director, DRD Cell, Howrah Zilla Parishad', PRD),
    ('RE-TENDER CORRIGENDUM.', 'OFFICE OF THE SUPERINTENDING ENGINEER P&RD DEPARTMENT, Darjeeling', PRD),
    ('NOTICE INVITING e-TENDER from the Office of the CMOH, Bankura', 'Memo No. 6256', HEALTH),
    ('Notice Inviting e-Tender :: Office of the Member Secretary, D.H & F.W.S & C.M.O.H, Paschim Medinipur', '', HEALTH),
    ('Quotation for supply of Deltamethrin SC 2.5% under NVBDCP of Bishnupur HD', 'Memo No - DHFWS/BHD/1', HEALTH),
    ('Notice Inviting Quotations from the Office of the Block Medical Officer of Health, Sarenga', '', HEALTH),
    ('AOC for washing & drying of Linen from Gandhi Memorial Hospital, Kalyani, Nadia', '', HEALTH),
    ('Notice Inviting Quotation for kit bag of JOSH team under NTEP', '', HEALTH),
    ('Notice Inviting E-Tender under Directorate of Forests', 'Office of the Divisional Forest Officer, Kangsabati South Division', 'Forests'),
    ('Assistant Director of Fisheries, Birbhum', '', 'Fisheries'),
    ('Notice Inviting E-Tender under Office of the Joint Director, Animal Resources Development Department', '', 'Animal Resources Development'),
    ('Notice For e-Auction', 'Office of the District Land and Land Reforms Officer, Darjeeling',
     'Land and Land Reforms and Refugee Relief and Rehabilitation'),
    ('Tender notice for supply of vehicle for the D.C. (F&S), Howrah', '', 'Food and Supplies'),
    ('Notice Inviting Online Tender No.: 97/Hda/Ec for height bar', 'under Haldia Municipality',
     'Urban Development and Municipal Affairs'),
    ('Notice Inviting e-Tender', 'Deputy Director of Agriculture (Admn), Murshidabad Krishi Bhawan', 'Agriculture'),
    ('Notice Inviting Tender for various work under Malda Irrigation Division', '', 'Irrigation and Waterways'),
    ('Work Order', 'Public Works Directorate', 'Public Works'),
    # Not enough evidence: the right answer is to leave these alone.
    ('NOTICE INVITING E-TENDER', 'OFFICE OF THE DISTRICT MAGISTRATE, ALIPURDUAR Memo.No:- 03/VI-Plan', None),
    ('District Election Offcer & District Magistrate, Birbhum', 'Memo No: 2123/Elec', None),
    ('e-Tender Notice for Supply of Food for the District Magistrate, Jalpaiguri', '', None),
    ('Notice For e-Auction', '', None),
    ('Tender notice', 'Maharani Nilima Prabha Institute for the Deaf & Dumb', None),
    ('District wise Market rates for stone chips, Sand, Bricks', 'Download the attachment', None),
]


def tender(title, description='', **extra):
    return {'id': 'x' + str(abs(hash((title, description)))), 'title': title, 'reference': description, 'district': 'Bankura',
            'department': 'Unclassified', 'opens': '2026-12-01', 'closes': '2026-12-30', 'documents': [], 'document': 'https://cdn.s3waas.gov.in/a/1234567890.pdf',
            'notice_type': 'Tender notice', 'source': 'x', 'checked': '2026-12-10'} | extra


class RuleTests(unittest.TestCase):
    def test_real_notices(self):
        wrong = []
        for title, description, expected in REAL:
            result = classify.classify(tender(title, description))
            got = result and result['department']
            if got != expected:
                wrong.append((title[:60], expected, got))
        self.assertEqual(wrong, [])

    def test_confidence_follows_the_kind_of_evidence(self):
        office = classify.classify(tender('Notice from the Office of the CMOH'))
        subject = classify.classify(tender('Supply of vaccine carriers'))
        self.assertEqual((office['confidence'], office['matched'], office['method']), ('high', 'cmoh', classify.VERSION))
        self.assertEqual((subject['confidence'], subject['matched']), ('medium', 'vaccine'))

    def test_the_issuing_office_beats_a_subject_mention(self):
        row = tender('Gram Panchayat invites tender for hospital boundary wall')
        self.assertEqual(classify.classify(row)['department'], PRD)

    def test_equally_strong_evidence_for_two_departments_assigns_nothing(self):
        row = tender('Joint notice by Gram Panchayat and the Divisional Forest Officer')
        self.assertIsNone(classify.classify(row))
        self.assertEqual({c['department'] for c in classify.candidates(row)}, {PRD, 'Forests'})

    def test_persons_with_disability_is_not_public_works(self):
        self.assertIsNone(classify.classify(tender('Aids for PWD beneficiaries (persons with disability)')))
        self.assertEqual(classify.classify(tender('PWD road repair'))['department'], 'Public Works')

    def test_matching_respects_word_boundaries(self):
        for text in ('Rationale for supply', 'Preforest clearing', 'Bdos list', 'Hospitality services', 'Electrical wiring in a school'):
            self.assertIsNone(classify.classify(tender(text)), text)

    def test_every_rule_names_a_registered_department_and_compiles(self):
        for department, level, phrases, cancels in classify.RULES:
            self.assertIn(department, registry.DEPARTMENT_NAMES)
            self.assertIn(level, (classify.OFFICE, classify.SUBJECT))
            for pattern in phrases + cancels:
                re.compile(pattern)
                self.assertEqual(pattern, pattern.lower(), 'text is lower-cased before matching: ' + pattern)


class ApplyTests(unittest.TestCase):
    def test_source_and_operator_values_are_never_overwritten(self):
        for basis in (None, {'method': 'operator', 'by': 1, 'at': 'x'}):
            row = tender('Gram Panchayat tender', department='Transport', **({'department_basis': basis} if basis else {}))
            classify.apply(row)
            self.assertEqual(row['department'], 'Transport')
            self.assertEqual(row.get('department_basis'), basis)

    def test_an_inferred_value_is_recomputed_and_cleared_when_evidence_goes(self):
        row = tender('Gram Panchayat tender')
        classify.apply(row)
        self.assertEqual((row['department'], row['department_basis']['method']), (PRD, classify.VERSION))
        row['title'] = 'General notice'
        row['reference'] = ''
        classify.apply(row)
        self.assertEqual(row['department'], 'Unclassified')
        self.assertNotIn('department_basis', row)

    def test_a_stale_rules_version_is_replaced(self):
        row = tender('Notice from CMOH office', department='Transport', department_basis={'method': 'rules-0', 'confidence': 'high', 'matched': 'x'})
        classify.apply(row)
        self.assertEqual((row['department'], row['department_basis']['method']), (HEALTH, classify.VERSION))


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db', 'ANTHROPIC_API_KEY': ''}))
        for target in ('services.api.catalog.today', 'services.api.main.today'):
            self.enterContext(mock.patch(target, return_value=date(2026, 12, 10)))
        self.client = self.enterContext(TestClient(app))

    def stored(self, tender_id):
        with catalog.connect() as db:
            return json.loads(db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()[0])


class StorageTests(Base):
    def test_importing_classifies_new_notices_and_keeps_manual_choices(self):
        page = (b'<table><tr><th>Title</th><th>Description</th><th>Start Date</th><th>End Date</th><th>File</th></tr>'
                b'<tr><td>Office of the CMOH</td><td>Memo 1</td><td>09/12/2026</td><td>16/12/2026</td>'
                b'<td><a href="https://cdn.s3waas.gov.in/s3a/uploads/2026/12/2026120900001.pdf">PDF</a></td></tr>'
                b'<tr><td>General notice</td><td>Memo 2</td><td>09/12/2026</td><td>16/12/2026</td>'
                b'<td><a href="https://cdn.s3waas.gov.in/s3a/uploads/2026/12/2026120900002.pdf">PDF</a></td></tr></table>')
        rows = import_bankura.parse(page, date(2026, 12, 10))
        with catalog.connect() as db:
            import_bankura.store_rows(db, rows)
        self.assertEqual(self.stored('2026120900001')['department'], HEALTH)
        self.assertEqual(self.stored('2026120900002')['department'], 'Unclassified')
        with catalog.connect() as db:  # an operator labels the second notice, then the district page is read again
            row = self.stored('2026120900002') | {'department': 'Tourism', 'department_basis': {'method': 'operator', 'by': 1, 'at': 'x'}}
            db.execute('UPDATE tenders SET data=? WHERE id=?', (json.dumps(row), '2026120900002'))
        later = import_bankura.parse(page, date(2026, 12, 11))
        with catalog.connect() as db:
            import_bankura.store_rows(db, later)
        self.assertEqual(self.stored('2026120900002')['department'], 'Tourism')
        self.assertEqual(self.stored('2026120900002')['department_basis']['method'], 'operator')
        self.assertEqual(self.stored('2026120900001')['checked'], '2026-12-11')

    def test_the_seeded_tenders_keep_their_source_department(self):
        with catalog.connect() as db:
            before = {row[0]: json.loads(row[1])['department'] for row in db.execute('SELECT id,data FROM tenders')}
            result = classify.reclassify_all(db)
            after = {row[0]: json.loads(row[1])['department'] for row in db.execute('SELECT id,data FROM tenders')}
        self.assertEqual(before, after)
        self.assertEqual((result['changed'], result['source_or_operator']), (0, len(before)))

    def test_the_tenders_api_filters_by_an_inferred_department_and_shows_why(self):
        with catalog.connect() as db:
            row = tender('Notice from CMOH Hooghly')
            classify.apply(row)
            db.execute('INSERT INTO tenders VALUES (?,?)', (row['id'], json.dumps(row)))
        found = [t for t in self.client.get('/api/tenders', params={'department': HEALTH}).json() if t['id'] == row['id']]
        self.assertEqual(found[0]['department_basis']['matched'], 'cmoh')


class AdminTests(Base):
    def setUp(self):
        super().setUp()
        self.client.post('/api/session/signup', json=dict(email='admin@example.test', password=PASSWORD))
        self.user = self.enterContext(TestClient(app))
        self.user.post('/api/session/signup', json=dict(email='user@example.test', password=PASSWORD))
        with catalog.connect() as db:
            db.execute("INSERT INTO admins SELECT id FROM users WHERE email='admin@example.test'")
            self.tied = tender('Joint notice by Gram Panchayat and the Divisional Forest Officer')
            self.plain = tender('General notice')
            for row in (self.tied, self.plain):
                db.execute('INSERT INTO tenders VALUES (?,?)', (row['id'], json.dumps(row)))
    def test_operators_only(self):
        anonymous = self.enterContext(TestClient(app))
        calls = [('get', '/api/admin/classification', None), ('post', '/api/admin/classification/rerun', None),
                 ('put', '/api/admin/tenders/%s/department' % self.plain['id'], {'department': 'Tourism'})]
        for method, path, body in calls:
            for client, expected in ((anonymous, 401), (self.user, 403)):
                response = getattr(client, method)(path, **({'json': body} if body else {}))
                self.assertEqual(response.status_code, expected, (method, path))

    def test_review_list_shows_candidates_for_ties(self):
        body = self.client.get('/api/admin/classification').json()
        self.assertEqual(body['rules_version'], classify.VERSION)
        by_id = {r['id']: r for r in body['review']}
        self.assertEqual({c['department'] for c in by_id[self.tied['id']]['candidates']}, {PRD, 'Forests'})
        self.assertEqual(by_id[self.plain['id']]['candidates'], [])
        self.assertEqual(body['summary']['unclassified'], len(body['review']))

    def test_operator_choice_is_final_validated_and_audited(self):
        path = '/api/admin/tenders/%s/department' % self.tied['id']
        self.assertEqual(self.client.put(path, json={'department': 'Not a department'}).status_code, 422)
        self.assertEqual(self.client.put('/api/admin/tenders/nope/department', json={'department': 'Forests'}).status_code, 404)
        response = self.client.put(path, json={'department': 'Forests'})
        self.assertEqual(response.status_code, 200, response.text)
        saved = self.stored(self.tied['id'])
        self.assertEqual((saved['department'], saved['department_basis']['method']), ('Forests', 'operator'))
        with catalog.connect() as db:
            classify.reclassify_all(db)
        self.assertEqual(self.stored(self.tied['id'])['department'], 'Forests')  # the rules do not undo it
        entry = self.client.get('/api/admin/audit').json()[0]
        self.assertEqual((entry['action'], entry['detail']['to'], entry['detail']['from']), ('department_set', 'Forests', 'Unclassified'))
        remaining = [r['id'] for r in self.client.get('/api/admin/classification').json()['review']]
        self.assertNotIn(self.tied['id'], remaining)

    def test_rerun_reports_and_audits(self):
        result = self.client.post('/api/admin/classification/rerun').json()
        self.assertIn('changed', result)
        self.assertEqual(self.client.get('/api/admin/audit').json()[0]['action'], 'classification_rerun')


if __name__ == '__main__':
    unittest.main()
