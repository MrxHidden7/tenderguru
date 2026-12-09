import os
import tempfile
import unittest
from unittest import mock
from datetime import date

from fastapi.testclient import TestClient

from services.api.catalog import budget
from services.api.import_bankura import parse
from services.api.main import app


class BudgetTests(unittest.TestCase):
    def test_budget(self):
        self.assertEqual(budget(official=12000, emd=20000)['label'], 'Official Budget')
        self.assertEqual(budget(emd=20000)['amount'], '1000000.00')
        self.assertEqual(budget(emd=4000, percentage=4)['amount'], '100000.00')
        for kind in ('fixed', 'capped', 'ambiguous', 'exempt'):
            self.assertIsNone(budget(emd=500, kind=kind)['amount'])
        self.assertIsNone(budget(emd=0)['amount'])
        self.assertIsNone(budget()['amount'])
        with self.assertRaises(ValueError):
            budget(emd=-1)

    def test_import(self):
        sample = b"""<table><tr><th>Title</th><th>Description</th><th>Start Date</th><th>End Date</th><th>File</th></tr>
        <tr><td>Test notice</td><td>Reference</td><td>08/12/2026</td><td>10/12/2026</td>
        <td><a href='https://cdn.s3waas.gov.in/path/123456789000.pdf'>View</a></td></tr></table>"""
        result = parse(sample, date(2026, 12, 9))
        self.assertEqual(result[0]['opens'], '2026-12-08')
        self.assertEqual(result[0]['id'], '123456789000')
        reordered = sample.replace(b'<th>Title</th><th>Description</th>', b'<th>Description</th><th>Title</th>')
        reordered = reordered.replace(b'<td>Test notice</td><td>Reference</td>', b'<td>Reference</td><td>Test notice</td>')
        self.assertEqual(parse(reordered, date(2026, 12, 9)), result)
        with self.assertRaises(ValueError):
            parse(sample.replace(b'cdn.s3waas.gov.in', b'example.org'), date(2026, 12, 9))
        with self.assertRaises(ValueError):
            parse(b'<p>Access unavailable</p>', date(2026, 12, 9))


class ApiTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # Windows keeps SQLite files locked
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/test.db'}))
        self.client = self.enterContext(TestClient(app))

    def test_catalog(self):
        rows = self.client.get('/api/tenders').json()
        self.assertEqual(len(rows), 7)
        self.assertEqual(self.client.get('/api/tenders?district=Purulia').json(), [])
        filtered = self.client.get('/api/tenders?q=Goalbari&district=Bankura').json()
        self.assertEqual(len(filtered), 2)
        found = self.client.get('/api/tenders/' + filtered[0]['id'])
        self.assertEqual(found.json()['document'], filtered[0]['document'])
        self.assertEqual(self.client.get('/api/tenders/unknown').status_code, 404)
        self.assertEqual(self.client.get('/tenders/unknown').status_code, 404)
        self.assertEqual(self.client.get('/tenders/' + filtered[0]['id']).status_code, 200)

    def test_session_and_save_isolation(self):
        tender_id = self.client.get('/api/tenders').json()[0]['id']
        path = '/api/saved/' + tender_id
        self.assertEqual(self.client.put(path).status_code, 401)
        credentials = dict(email='one@example.test', password='a test password for accounts')
        self.assertEqual(self.client.post('/api/session/signup', json=credentials).status_code, 200)
        self.assertEqual(self.client.put(path, headers={'Origin': 'https://example.org'}).status_code, 403)
        self.assertTrue(self.client.put(path).json()['saved'])
        self.assertEqual(len(self.client.get('/api/tenders?saved=true').json()), 1)
        self.client.delete('/api/session')
        other = credentials | {'email': 'two@example.test'}
        self.assertEqual(self.client.post('/api/session/signup', json=other).status_code, 200)
        self.assertEqual(self.client.get('/api/tenders?saved=true').json(), [])
        self.client.delete('/api/session')
        self.assertEqual(self.client.post('/api/session/login', json=credentials).status_code, 200)
        self.assertFalse(self.client.delete(path).json()['saved'])
        self.assertEqual(self.client.get('/api/tenders?saved=true').json(), [])

    def test_award_directory_and_operator_import(self):
        from services.api.catalog import connect

        records = self.client.get('/api/awards?district=Kolkata').json()
        self.assertEqual(len(records), 3)
        self.assertTrue(all(row['source'].startswith('https://www.adb.org/') for row in records))
        award = records[0] | {'id': 'test-only-award', 'contractor': 'Test contractor'}
        body = {'awards': [award]}
        self.assertEqual(self.client.post('/api/admin/awards', json=body).status_code, 401)
        credentials = dict(email='operator@example.test', password='a test password for accounts')
        self.client.post('/api/session/signup', json=credentials)
        self.assertEqual(self.client.post('/api/admin/awards', json=body).status_code, 403)
        with connect() as db:
            db.execute('INSERT INTO admins SELECT id FROM users WHERE email=?', (credentials['email'],))
        self.assertTrue(self.client.get('/api/session').json()['admin'])
        self.assertEqual(self.client.post('/api/admin/awards',
                         json={'awards':[award | {'business_email':'team@example.test', 'contact_source':None}]}).status_code, 422)
        self.assertEqual(self.client.post('/api/admin/awards', json=body).json(), {'records':1})
        self.assertEqual(self.client.post('/api/admin/awards', json=body).status_code, 200)
        self.assertEqual(len(self.client.get('/api/awards?q=Test+contractor').json()), 1)
        self.assertEqual(len(self.client.get('/api/admin/sources').json()['imports']), 2)
        for content in ('<p>Access unavailable</p>', ' '):
            invalid_capture = {'html': content, 'checked': '2026-12-09'}
            self.assertEqual(self.client.post('/api/admin/bankura', json=invalid_capture).status_code, 422)

    def test_assistant_scope_and_provider_configuration(self):
        path = '/api/assistant'
        bankura = {'question': 'Find me ten PWD contractors in Bankura with contacts'}
        self.assertEqual(self.client.post(path, json=bankura).status_code, 401)
        self.client.post('/api/session/signup', json=dict(email='ai@example.test', password='a test password for accounts'))
        self.assertEqual(self.client.post(path, json=bankura).json()['evidence'], [])
        question = {'question': 'Find contractors in Kolkata'}
        with mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY':'', 'TENDERGURU_CLAUDE_MODEL':''}):
            self.assertEqual(self.client.post(path, json=question).status_code, 503)
        with mock.patch('services.api.main.ask_claude', return_value={'answer':'test', 'evidence':[]}) as provider:
            self.assertEqual(self.client.post(path, json=question).status_code, 200)
            self.assertTrue(all(row['district'] == 'Kolkata' for row in provider.call_args.args[1]))

    def test_deadline_and_budget_filters(self):
        rows = self.client.get('/api/tenders?closes_from=2026-12-16&closes_to=2026-12-16').json()
        self.assertEqual(len(rows), 2)
        self.assertEqual(self.client.get('/api/tenders?closes_from=2026-12-20&closes_to=2026-12-16').status_code, 422)
        self.assertEqual(self.client.get('/api/tenders?budget_min=100').json(), [])
        self.assertEqual(len(self.client.get('/api/tenders?budget_type=missing').json()), 7)
        self.assertEqual(self.client.get('/api/tenders?budget_min=100&budget_max=50').status_code, 422)
        tender_id = rows[0]['id']
        download = self.client.get('/api/calendar/' + tender_id)
        self.assertEqual(download.status_code, 200)
        self.assertIn('DTSTART;VALUE=DATE:20261216', download.text)
        self.assertEqual(self.client.get('/api/deadlines').status_code, 401)
        credentials = {'email':'notice@example.test', 'password':'a test password for accounts'}
        self.client.post('/api/session/signup', json=credentials)
        self.client.put('/api/saved/' + tender_id)
        with mock.patch('services.api.main.today', return_value=date(2026, 12, 9)):
            self.assertEqual([row['id'] for row in self.client.get('/api/deadlines').json()], [tender_id])
        with mock.patch('services.api.main.today', return_value=date(2026, 12, 17)):
            self.assertEqual(self.client.get('/api/deadlines').json(), [])

    def test_document_evidence_comes_from_selected_tender(self):
        self.client.post('/api/session/signup',
                         json={'email':'pdf@example.test', 'password':'a test password for accounts'})
        record = self.client.get('/api/tenders').json()[0]
        with mock.patch('services.api.main.ask_claude', return_value={'answer':'test', 'evidence':[]}) as provider:
            response = self.client.post('/api/assistant', json={
                'question':'Find the eligibility criteria.', 'scope':'tenders', 'tender_id':record['id']})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(provider.call_args.kwargs['document'], record['document'])

    def test_district_source_import(self):
        from services.api.district_sources import import_district

        sample = b"""<table><tr><th>Title</th><th>Description</th><th>Start Date</th><th>End Date</th><th>File</th></tr>
        <tr><td>Test district notice</td><td>Ref</td><td>09/12/2026</td><td>16/12/2026</td>
        <td><a href='https://cdn.s3waas.gov.in/path/123456789000.pdf'>View</a></td></tr></table>"""
        self.assertEqual(import_district('Birbhum', sample, date(2026, 12, 9)), 1)
        result = self.client.get('/api/tenders?district=Birbhum').json()
        self.assertEqual(result[0]['id'], 'birbhum-123456789000')
        self.assertTrue(result[0]['source'].startswith('https://birbhum.gov.in/'))
        import_district('Birbhum', sample, date(2026, 12, 9))
        self.assertEqual(len(self.client.get('/api/tenders?district=Birbhum').json()), 1)

    def test_claude_pdf_citation_response(self):
        import json

        from services.api.assistant import ask_claude

        row = self.client.get('/api/tenders').json()[0]
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({'content': [
            {'type': 'text', 'text': 'See the official notice.', 'citations': [
                {'type': 'page_location', 'start_page_number': 2}]}]}).encode()
        with (mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY':'test-key', 'TENDERGURU_CLAUDE_MODEL':'test-model'}),
              mock.patch('services.api.assistant.reserve_call'),
              mock.patch('services.api.assistant.urlopen', return_value=response) as provider):
            result = ask_claude('What does the notice say?', [row], 1, document=row['document'])
        self.assertEqual(result['pdf_pages'], [2])
        body = json.loads(provider.call_args.args[0].data)
        self.assertEqual(body['messages'][0]['content'][0]['source']['url'], row['document'])
        self.assertTrue(body['messages'][0]['content'][0]['citations']['enabled'])

    def test_listing_pagination_stays_within_source(self):
        from services.api.district_sources import SOURCES, next_listing_page
        base = SOURCES['Birbhum']
        self.assertEqual(next_listing_page(base, base, b'<a rel="next" href="page/2/">More</a>'), base + 'page/2/')
        self.assertIsNone(next_listing_page(base, base, b'<a rel="next" href="//example.org/">Next</a>'))
        self.assertIsNone(next_listing_page(base, base, b'<a href="/unrelated/">Next</a>'))

    def test_company_and_pipeline_are_private(self):
        self.assertEqual(self.client.get('/api/workspace').status_code,401)
        self.client.post('/api/session/signup',json={'email':'a@example.test','password':'long testing password'})
        self.assertEqual(self.client.put('/api/workspace/profile',json={'name':'Example company'}).status_code,200)
        tid=self.client.get('/api/tenders').json()[0]['id']
        self.assertEqual(self.client.put('/api/workspace/bids/'+tid,json={'stage':'Preparing'}).status_code,200)
        self.assertEqual(self.client.get('/api/workspace').json()['bids'][0]['stage'],'Preparing')
        self.client.delete('/api/session')
        self.client.post('/api/session/signup',json={'email':'b@example.test','password':'long testing password'})
        self.assertEqual(self.client.get('/api/workspace').json(),{'profile':{},'bids':[]})
