import os
import tempfile
import unittest
from datetime import date
from unittest import mock

from fastapi.testclient import TestClient

from services.api import catalog, contractors, pipeline
from services.api.main import app


def award(id, contractor, **changes):
    row = dict(id=id, contractor=contractor, title='Water works ' + id, reference='R-' + id,
               district='Bankura', department='Public Works', category='Water infrastructure',
               awarded='2024-05-01', amount='1000.00', currency='INR', source='https://example.test/a')
    row.update(changes)
    return row


class IdentityTests(unittest.TestCase):
    def test_normalisation_merges_only_exact_equivalents(self):
        self.assertEqual(contractors.normalize_name('Larsen & Toubro Limited'),
                         contractors.normalize_name('Larsen and Toubro Ltd.'))
        self.assertNotEqual(contractors.normalize_name('ABC Constructions Pvt Ltd'),
                            contractors.normalize_name('ABC Construction Pvt Ltd'))

    def test_spelling_variants_become_one_contractor_with_aliases(self):
        profiles = contractors.build_profiles([award('1', 'Larsen & Toubro Limited'),
                                               award('2', 'Larsen & Toubro Limited'),
                                               award('3', 'Larsen and Toubro Ltd.')])
        self.assertEqual(len(profiles), 1)
        profile = next(iter(profiles.values()))
        self.assertEqual((profile['name'], profile['award_count']), ('Larsen & Toubro Limited', 3))
        self.assertEqual(profile['aliases'], ['Larsen and Toubro Ltd.'])

    def test_similar_names_are_flagged_not_merged(self):
        profiles = contractors.build_profiles([award('1', 'ABC Constructions Pvt Ltd'),
                                               award('2', 'ABC Construction Pvt Ltd'),
                                               award('3', 'Totally Different Works')])
        self.assertEqual(len(profiles), 3)
        pairs = contractors.possible_duplicates(profiles)
        self.assertEqual(len(pairs), 1)
        self.assertEqual({pairs[0]['a'], pairs[0]['b']},
                         {contractors.contractor_id('ABC Constructions Pvt Ltd'),
                          contractors.contractor_id('ABC Construction Pvt Ltd')})

    def test_duplicate_award_ids_are_not_double_counted(self):
        profile = next(iter(contractors.build_profiles([award('1', 'X Ltd'), award('1', 'X Ltd')]).values()))
        self.assertEqual(profile['award_count'], 1)


class ProfileTests(unittest.TestCase):
    def test_currencies_are_never_mixed(self):
        profile = next(iter(contractors.build_profiles([
            award('1', 'X Ltd', amount='100.00', currency='INR'), award('2', 'X Ltd', amount='300.00', currency='INR'),
            award('3', 'X Ltd', amount='50.00', currency='USD'), award('4', 'X Ltd', amount=None)]).values()))
        self.assertEqual(profile['values']['INR'], {'count': 2, 'total': '400.00', 'average': '200.00', 'largest': '300.00'})
        self.assertEqual(profile['values']['USD']['total'], '50.00')
        self.assertEqual(profile['undisclosed_value_count'], 1)
        self.assertIn('not company revenue', profile['note'])

    def test_contacts_need_their_own_source(self):
        with_source = award('1', 'X Ltd', business_email='a@x.test', website='https://x.test',
                            contact_source='https://x.test/contact')
        without = award('2', 'Y Ltd', business_email='guess@y.test')
        profiles = contractors.build_profiles([with_source, without])
        x, y = profiles[contractors.contractor_id('X Ltd')], profiles[contractors.contractor_id('Y Ltd')]
        self.assertEqual({c['type'] for c in x['contacts']}, {'email', 'website'})
        self.assertTrue(all(c['source'] == 'https://x.test/contact' for c in x['contacts']))
        self.assertEqual((y['contacts'], y['contact_available']), ([], False))

    def test_no_registered_district_is_invented(self):
        profile = next(iter(contractors.build_profiles([award('1', 'X Ltd')]).values()))
        self.assertIsNone(profile['registered_district'])
        self.assertEqual(profile['project_districts'], ['Bankura'])

    def test_dates_and_lists(self):
        profile = next(iter(contractors.build_profiles([
            award('1', 'X Ltd', awarded='2022-01-01'), award('2', 'X Ltd', awarded='2024-03-03', district='Purulia'),
            award('3', 'X Ltd', awarded=None)]).values()))
        self.assertEqual((profile['earliest_award'], profile['latest_award']), ('2022-01-01', '2024-03-03'))
        self.assertEqual(profile['project_districts'], ['Bankura', 'Purulia'])


class ContractorApiTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/test.db'}))
        self.client = self.enterContext(TestClient(app))
        self.other = self.enterContext(TestClient(app))

    def sign_up(self, client, email):
        response = client.post('/api/session/signup', json=dict(email=email, password='a test password for accounts'))
        self.assertEqual(response.status_code, 200)

    def first_id(self):
        return self.client.get('/api/contractors').json()[0]['id']

    def test_search_profile_and_unknown(self):
        rows = self.client.get('/api/contractors').json()
        self.assertGreaterEqual(len(rows), 3)
        profile = self.client.get('/api/contractors/' + rows[0]['id']).json()
        self.assertEqual(profile['id'], rows[0]['id'])
        self.assertTrue(profile['awards'])
        self.assertEqual(self.client.get('/api/contractors/c-nobody').status_code, 404)
        self.assertEqual(self.client.get('/contractors/c-nobody').status_code, 404)
        self.assertEqual(self.client.get('/contractors/' + rows[0]['id']).status_code, 200)
        self.assertEqual(self.client.get('/contractors').status_code, 200)

    def test_seeded_text_is_decoded_as_utf8(self):
        for profile in contractors.build_profiles().values():
            for row in profile['awards']:
                self.assertNotIn('Â', row['reference'] + row['title'])

    def test_filters(self):
        everyone = {r['id'] for r in self.client.get('/api/contractors').json()}
        with_email = {r['id'] for r in self.client.get('/api/contractors?has_email=true').json()}
        self.assertTrue(with_email and with_email <= everyone)
        for row in self.client.get('/api/contractors?has_email=true').json():
            self.assertTrue(row['contact_available'])
        self.assertEqual(self.client.get('/api/contractors?district=Atlantis').json(), [])
        self.assertEqual(self.client.get('/api/contractors?q=zzzznothing').json(), [])
        self.assertEqual(self.client.get('/api/contractors?min_awards=0').status_code, 422)

    def test_compare(self):
        ids = [r['id'] for r in self.client.get('/api/contractors').json()[:2]]
        body = self.client.get('/api/contractors/compare?ids=' + ','.join(ids)).json()
        self.assertEqual([r['id'] for r in body], ids)
        self.assertEqual(self.client.get('/api/contractors/compare?ids=' + ids[0]).status_code, 422)
        self.assertEqual(self.client.get('/api/contractors/compare?ids=' + ids[0] + ',c-nobody').status_code, 404)

    def test_saved_contractors_are_private(self):
        cid = self.first_id()
        self.assertEqual(self.client.put('/api/saved-contractors/' + cid).status_code, 401)
        self.sign_up(self.client, 'one@example.test')
        self.sign_up(self.other, 'two@example.test')
        self.assertTrue(self.client.put('/api/saved-contractors/' + cid).json()['saved'])
        self.assertEqual([r['id'] for r in self.client.get('/api/saved-contractors').json()], [cid])
        self.assertEqual(self.other.get('/api/saved-contractors').json(), [])
        self.assertEqual(self.client.put('/api/saved-contractors/c-nobody').status_code, 404)
        self.client.delete('/api/saved-contractors/' + cid)
        self.assertEqual(self.client.get('/api/saved-contractors').json(), [])

    def test_share_is_public_and_minimal(self):
        cid = self.first_id()
        body = self.client.get(f'/api/contractors/{cid}/share').json()
        self.assertIn('TENDERGURU | CONTRACTOR PROFILE', body['text'])
        self.assertIn('/contractors/' + cid, body['url'])
        self.assertNotIn('@', body['text'])

    def test_corrections_and_admin_review(self):
        cid = self.first_id()
        request = {'kind': 'removal', 'field': 'business_email', 'message': 'This address is not a business contact.'}
        self.assertEqual(self.client.post(f'/api/contractors/{cid}/corrections', json=request).status_code, 401)
        self.sign_up(self.client, 'one@example.test')
        self.assertEqual(self.client.post(f'/api/contractors/{cid}/corrections', json=dict(request, kind='delete')).status_code, 422)
        self.assertEqual(self.client.post(f'/api/contractors/{cid}/corrections', json=dict(request, message='no')).status_code, 422)
        for _ in range(10):
            self.assertEqual(self.client.post(f'/api/contractors/{cid}/corrections', json=request).status_code, 200)
        self.assertEqual(self.client.post(f'/api/contractors/{cid}/corrections', json=request).status_code, 429)
        self.assertEqual(self.client.get('/api/admin/corrections').status_code, 403)
        self.assertEqual(self.client.get('/api/admin/contractor-duplicates').status_code, 403)
        with catalog.connect() as db:
            db.execute('INSERT INTO admins SELECT id FROM users WHERE email=?', ('one@example.test',))
        self.assertEqual(len(self.client.get('/api/admin/corrections').json()), 10)
        self.assertIsInstance(self.client.get('/api/admin/contractor-duplicates').json(), list)


class PipelineApiTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/test.db'}))
        self.enterContext(mock.patch('services.api.catalog.today', return_value=date(2026, 12, 10)))
        self.enterContext(mock.patch('services.api.main.today', return_value=date(2026, 12, 10)))
        self.client = self.enterContext(TestClient(app))
        self.other = self.enterContext(TestClient(app))
        for client, email in ((self.client, 'one@example.test'), (self.other, 'two@example.test')):
            client.post('/api/session/signup', json=dict(email=email, password='a test password for accounts'))
        rows = self.client.get('/api/tenders').json()
        self.tender = next(r for r in rows if r['closes'] == '2026-12-16')['id']

    def put(self, **body):
        return self.client.put('/api/pipeline/' + self.tender, json=body)

    def test_default_stages(self):
        self.assertEqual(len(pipeline.DEFAULT_STAGES), 13)
        board = self.client.get('/api/pipeline').json()
        self.assertEqual(board['stages'], pipeline.DEFAULT_STAGES)

    def test_requires_sign_in(self):
        with TestClient(app) as anonymous:
            for path in ('/api/pipeline', '/api/calendar', '/api/calendar.ics'):
                self.assertEqual(anonymous.get(path).status_code, 401, path)

    def test_update_and_board(self):
        self.assertEqual(self.put(stage='Interested', priority='High', internal_deadline='2026-12-14',
                                  note='Call the engineer first').status_code, 200)
        board = self.client.get('/api/pipeline').json()
        card = board['columns']['Interested'][0]
        self.assertEqual((card['priority'], card['internal_deadline'], card['note']),
                         ('High', '2026-12-14', 'Call the engineer first'))
        self.assertEqual(card['tender']['id'], self.tender)
        self.put(clear_deadline=True)
        self.assertIsNone(self.client.get('/api/pipeline').json()['columns']['Interested'][0]['internal_deadline'])

    def test_validation(self):
        self.assertEqual(self.put().status_code, 422)
        self.assertEqual(self.put(stage='Nonsense').status_code, 422)
        self.assertEqual(self.put(priority='Whenever').status_code, 422)
        self.assertEqual(self.put(internal_deadline='not-a-date').status_code, 422)
        self.assertEqual(self.client.put('/api/pipeline/missing', json={'stage': 'Won'}).status_code, 404)

    def test_pipeline_is_private_to_each_user(self):
        self.put(stage='Bookmarked', note='secret plan')
        other = self.other.get('/api/pipeline').json()
        self.assertTrue(all(not cards for cards in other['columns'].values()))
        self.assertNotIn('secret plan', self.client.get(f'/api/tenders/{self.tender}/share').text)
        self.assertNotIn('secret plan', self.client.get(f'/api/tenders/{self.tender}').text)

    def test_legacy_workspace_endpoint_still_works(self):
        response = self.client.put(f'/api/workspace/bids/{self.tender}', json={'stage': 'Preparing'})
        self.assertEqual(response.status_code, 200)
        board = self.client.get('/api/pipeline').json()
        self.assertEqual(len(board['columns']['Legacy: Preparing']), 1)
        self.assertEqual(self.client.put(f'/api/workspace/bids/{self.tender}', json={'stage': 'Bad'}).status_code, 422)

    def test_custom_stages(self):
        self.assertEqual(self.client.post('/api/pipeline/stages', json={'name': 'Awaiting EMD'}).status_code, 200)
        self.assertEqual(self.client.post('/api/pipeline/stages', json={'name': 'awaiting emd'}).status_code, 422)
        self.assertEqual(self.client.post('/api/pipeline/stages', json={'name': 'Won'}).status_code, 422)
        self.assertIn('Awaiting EMD', self.client.get('/api/pipeline').json()['stages'])
        self.assertNotIn('Awaiting EMD', self.other.get('/api/pipeline').json()['stages'])
        self.assertEqual(self.put(stage='Awaiting EMD').status_code, 200)
        self.assertEqual(self.client.delete('/api/pipeline/stages/Awaiting EMD').status_code, 409)
        self.put(stage='Won')
        self.assertEqual(self.client.delete('/api/pipeline/stages/Awaiting EMD').status_code, 200)
        self.assertEqual(self.client.delete('/api/pipeline/stages/Won').status_code, 404)
        for index in range(pipeline.MAX_CUSTOM_STAGES):
            self.assertEqual(self.client.post('/api/pipeline/stages', json={'name': f'Stage {index}'}).status_code, 200)
        self.assertEqual(self.client.post('/api/pipeline/stages', json={'name': 'One too many'}).status_code, 422)

    def test_activity_history(self):
        self.put(stage='Interested')
        self.put(stage='Ready to Submit', priority='Urgent', note='x')
        actions = [row['action'] for row in self.client.get(f'/api/pipeline/{self.tender}/activity').json()]
        self.assertIn('Stage Interested to Ready to Submit', actions)
        self.assertIn('Priority set to Urgent', actions)
        self.assertIn('Private note updated', actions)
        self.assertEqual(self.other.get(f'/api/pipeline/{self.tender}/activity').json(), [])

    def test_calendar_events_and_reminders(self):
        self.put(stage='Interested', internal_deadline='2026-12-12')
        body = self.client.get('/api/calendar').json()
        kinds = {(e['type'], e['date']) for e in body['events'] if e['tender_id'] == self.tender}
        self.assertIn(('listing_closes', '2026-12-16'), kinds)
        self.assertIn(('internal_deadline', '2026-12-12'), kinds)
        due = {(r['days_before'], r['remind_on']) for r in body['reminders'] if r['tender_id'] == self.tender}
        self.assertEqual(due, {(3, '2026-12-13'), (2, '2026-12-14'), (1, '2026-12-15')})
        self.assertTrue(any('date-based' in note for note in body['notes']))
        self.put(stage='Won')
        self.assertEqual([r for r in self.client.get('/api/calendar').json()['reminders'] if r['tender_id'] == self.tender], [])

    def test_calendar_range_and_isolation(self):
        self.put(stage='Interested')
        self.assertEqual(self.client.get('/api/calendar?start=2026-12-20').json()['events'], [])
        self.assertEqual(self.client.get('/api/calendar?start=2026-12-20&end=2026-12-01').status_code, 422)
        self.assertEqual(self.other.get('/api/calendar').json()['events'], [])

    def test_ics_feed(self):
        self.put(stage='Interested', internal_deadline='2026-12-12')
        response = self.client.get('/api/calendar.ics')
        self.assertEqual(response.headers['content-type'].split(';')[0], 'text/calendar')
        self.assertIn('BEGIN:VCALENDAR', response.text)
        self.assertIn('DTSTART;VALUE=DATE:20261216', response.text)
        self.assertIn('Internal deadline', response.text)

    def test_ics_escaping(self):
        text = pipeline.to_ics([{'tender_id': 'a', 'type': 'listing_closes', 'date': '2026-12-16',
                                 'title': 'Pipes, valves; "fittings"\nline2', 'stage': None}])
        self.assertIn('Pipes\\, valves\\; "fittings"\\nline2', text)


if __name__ == '__main__':
    unittest.main()
