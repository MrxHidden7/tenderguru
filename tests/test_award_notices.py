import json
import os
import tempfile
import unittest
from datetime import date
from unittest import mock

from fastapi.testclient import TestClient

from services.api import awards, catalog, contractors
from services.api.import_bankura import parse
from services.api.main import app

PASSWORD = 'a test password for accounts'
DOC = 'https://cdn.s3waas.gov.in/s3abc/uploads/2026/08/%s.pdf'


def listing(*titles):
    rows = ''.join('<tr><td>%s</td><td>Memo %d</td><td>05/08/2026</td><td>05/09/2026</td><td><a href="%s">PDF</a></td></tr>'
                   % (title, number, DOC % ('1785932598%04d' % number)) for number, title in enumerate(titles, 1))
    return ('<html><body><table><tr><th>Title</th><th>Description</th><th>Start Date</th><th>End Date</th><th>File</th></tr>'
            + rows + '</table></body></html>').encode()


def notice(n, title='Work Order', **extra):
    return {'id': 'murshidabad-%d' % n, 'title': title, 'reference': 'Public Works Directorate', 'district': 'Murshidabad',
            'department': 'Unclassified', 'opens': '2026-08-05', 'closes': '2026-09-05', 'documents': [], 'document': DOC % ('1785932598%04d' % n),
            'notice_type': 'Award notice', 'source': 'https://murshidabad.gov.in/notice_category/tenders/', 'checked': '2026-12-10'} | extra


class DetectionTests(unittest.TestCase):
    def kinds(self, *titles):
        return [row['notice_type'] for row in parse(listing(*titles), date(2026, 12, 10), district='Murshidabad')]

    def test_award_notices_are_told_apart_from_invitations(self):
        self.assertEqual(self.kinds(
            'Work Order', 'Work Order for providing service of Barber Work at Berhampore Mental Hospital', 'Tender Result for road repair',
            'Result of e-Tender No. 12/2026', 'Award of Contract for school building', 'Acceptance of Tender', 'Letter of Acceptance for supply'),
            ['Award notice'] * 7)
        self.assertEqual(self.kinds(
            'CMOH invites e-tender for supply of stationery on work order basis', 'Notice Inviting Tender for road work',
            'e-Tender notice for hire of vehicle', 'Expression of Interest for consultancy', 'Short quotation for office furniture',
            'Notice for supply of medicines'), ['Tender notice'] * 6)

    def test_cancellations_and_corrigenda_keep_their_own_type(self):
        self.assertEqual(self.kinds('Cancellation of work order', 'Corrigendum to tender result'), ['Cancellation notice', 'Corrigendum'])


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db', 'ANTHROPIC_API_KEY': ''}))
        for target in ('services.api.catalog.today', 'services.api.main.today'):
            self.enterContext(mock.patch(target, return_value=date(2026, 12, 10)))
        self.client = self.enterContext(TestClient(app))
        self.client.post('/api/session/signup', json=dict(email='admin@example.test', password=PASSWORD))
        self.user = self.enterContext(TestClient(app))
        self.user.post('/api/session/signup', json=dict(email='user@example.test', password=PASSWORD))
        with catalog.connect() as db:
            db.execute("INSERT INTO admins SELECT id FROM users WHERE email='admin@example.test'")
            db.execute('DELETE FROM tenders')
            db.execute('DELETE FROM awards')
        self.put(notice(1), notice(2, 'Tender Result for road repair'), notice(3, 'Invites tender', notice_type='Tender notice', opens='2026-12-01', closes='2026-12-30'))

    def put(self, *rows):
        with catalog.connect() as db:
            for row in rows:
                db.execute('INSERT INTO tenders VALUES (?,?)', (row['id'], json.dumps(row)))

    def record(self, n=1, **body):
        body = {'contractor': 'Shyam Construction', 'department': 'Public Works', 'category': 'road-construction',
                'amount': '125000.50', 'awarded': '2026-08-04'} | body
        return self.client.put('/api/admin/award-notices/murshidabad-%d' % n, json=body)


class StatusTests(Base):
    def test_an_award_notice_is_not_an_open_tender(self):
        shown = {t['id']: t['status'] for t in self.client.get('/api/tenders').json()}
        self.assertEqual(shown['murshidabad-1'], 'Award notice')
        self.assertEqual(shown['murshidabad-3'], 'Open')
        only = {t['id'] for t in self.client.get('/api/tenders', params={'status': 'Award notice'}).json()}
        self.assertEqual(only, {'murshidabad-1', 'murshidabad-2'})
        self.assertEqual({t['id'] for t in self.client.get('/api/tenders', params={'status': 'Open'}).json()}, {'murshidabad-3'})

    def test_award_notices_are_not_offered_for_document_reading(self):
        from services.api import docread
        with catalog.connect() as db:
            self.assertEqual([r['id'] for r in docread.candidates(db)], ['murshidabad-3'])


class AdminTests(Base):
    def test_operators_only(self):
        anonymous = self.enterContext(TestClient(app))
        for client, expected in ((anonymous, 401), (self.user, 403)):
            self.assertEqual(client.get('/api/admin/award-notices').status_code, expected)
            self.assertEqual(client.put('/api/admin/award-notices/murshidabad-1', json={'contractor': 'X Co', 'department': 'Public Works', 'category': 'road-construction'}).status_code, expected)
            self.assertEqual(client.delete('/api/admin/award-notices/murshidabad-1').status_code, expected)

    def test_listing_shows_only_award_notices_pending_first(self):
        self.assertEqual(self.record(1).status_code, 200)
        data = self.client.get('/api/admin/award-notices').json()
        self.assertEqual([n['id'] for n in data['notices']], ['murshidabad-2', 'murshidabad-1'])
        self.assertEqual((data['recorded'], data['notices'][1]['award']['contractor']), (1, 'Shyam Construction'))
        self.assertIn('Public Works', data['departments'])
        self.assertTrue(all(n['document'].startswith('https://cdn.s3waas.gov.in/') for n in data['notices']))

    def test_recording_creates_a_sourced_award_that_feeds_the_directory_and_contractor_profiles(self):
        award = self.record(1).json()
        self.assertEqual((award['id'], award['source'], award['district'], award['category']),
                         ('notice-murshidabad-1', DOC % '17859325980001', 'Murshidabad', 'Road construction'))
        self.assertEqual((award['amount'], award['awarded'], award['currency']), ('125000.50', '2026-08-04', 'INR'))
        found = self.client.get('/api/awards', params={'q': 'shyam'}).json()
        self.assertEqual([a['id'] for a in found], ['notice-murshidabad-1'])
        self.assertTrue(any(p['name'] == 'Shyam Construction' for p in contractors.build_profiles().values()))
        self.assertEqual(self.client.get('/api/admin/audit').json()[0]['action'], 'award_recorded')

    def test_recording_again_updates_rather_than_duplicates(self):
        self.record(1)
        again = self.record(1, contractor='Shyam Construction Pvt Ltd', amount=None).json()
        self.assertEqual((again['contractor'], again['amount']), ('Shyam Construction Pvt Ltd', None))
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM awards').fetchone()[0], 1)
        self.assertTrue(self.client.get('/api/admin/audit').json()[0]['detail']['updated'])

    def test_only_award_notices_can_be_recorded_and_inputs_are_validated(self):
        self.assertEqual(self.record(3).status_code, 422)                      # an invitation to bid is not an award
        self.assertEqual(self.client.put('/api/admin/award-notices/nope', json={'contractor': 'X Co', 'department': 'Public Works',
                                                                               'category': 'road-construction'}).status_code, 404)
        for bad in ({'department': 'Ministry of Magic'}, {'category': 'spaceships'}, {'contractor': ' '}, {'amount': '-5'}, {'amount': '0'},
                    {'awarded': 'yesterday'}):
            self.assertEqual(self.record(1, **bad).status_code, 422, bad)
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM awards').fetchone()[0], 0)

    def test_a_mistaken_award_can_be_removed_but_imported_awards_cannot(self):
        with catalog.connect() as db:
            before = db.execute('SELECT COUNT(*) FROM awards').fetchone()[0]
        self.record(1)
        self.assertEqual(self.client.delete('/api/admin/award-notices/murshidabad-1').json(), {'removed': True})
        self.assertEqual(self.client.delete('/api/admin/award-notices/murshidabad-1').status_code, 404)
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM awards').fetchone()[0], before)
            db.execute('INSERT INTO awards VALUES (?,?)', ('imported-1', json.dumps({'id': 'imported-1'})))
        self.assertEqual(self.client.delete('/api/admin/award-notices/imported-1').status_code, 404)   # only notice-prefixed awards
        self.assertEqual(self.client.get('/api/admin/audit').json()[0]['action'], 'award_removed')

    def test_a_later_sync_does_not_erase_a_recorded_award(self):
        self.record(1)
        from services.api.import_bankura import store_rows
        row = notice(1, 'Work Order') | {'checked': '2026-12-11'}
        with catalog.connect() as db:
            store_rows(db, [row])
        self.assertEqual(len(self.client.get('/api/awards', params={'q': 'shyam'}).json()), 1)


class ModelTests(unittest.TestCase):
    def test_award_from_notice_refuses_non_award_notices(self):
        with self.assertRaises(ValueError):
            awards.award_from_notice(notice(1, notice_type='Tender notice'), 'X Co', 'Public Works', 'Road construction')
        built = awards.award_from_notice(notice(1), 'X Co', 'Public Works', 'Road construction')
        self.assertEqual((built.id, str(built.source)), ('notice-murshidabad-1', DOC % '17859325980001'))


if __name__ == '__main__':
    unittest.main()
