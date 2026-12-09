import json
import os
import tempfile
import unittest
from datetime import date
from unittest import mock
from urllib.parse import parse_qs, unquote, urlparse

from fastapi.testclient import TestClient

from services.api import catalog
from services.api.budget import budget
from services.api.main import app, with_social_tags
from services.api.sharing import FORMATS, bulk_text, channels, share_text

BASE = 'https://tenders.example.test'


def sample(**changes):
    row = dict(id='111', title='Road repair at Block A', department='Public Works', district='Bankura',
               reference='NIT-7/2026', closes='2026-12-28', opens='2026-12-09', status='Open',
               document='https://cdn.s3waas.gov.in/x/111.pdf', budget=budget(emd=20000))
    row.update(changes)
    return row


class ShareTextTests(unittest.TestCase):
    def test_estimated_budget_is_labelled(self):
        text = share_text(sample(), BASE)
        self.assertIn('TENDERGURU | TENDER OPPORTUNITY', text)
        self.assertIn('Budget: ₹10,00,000 (Estimated from EMD; actual value may differ)', text)
        self.assertIn('Closing Date: 28 Dec 2026', text)
        self.assertIn(BASE + '/tenders/111', text)
        self.assertTrue(text.endswith('Shared via TenderGuru'))

    def test_official_budget_and_missing_fields(self):
        text = share_text(sample(budget=budget(official=1234567)), BASE)
        self.assertIn('Budget: ₹12,34,567 (Official)', text)
        text = share_text(sample(budget=budget()), BASE)
        self.assertNotIn('Budget:', text)
        self.assertNotIn('EMD:', text)
        self.assertNotIn('Tender Fee:', text)
        self.assertNotIn('Work Duration:', text)

    def test_detailed_includes_available_optional_fields_only(self):
        text = share_text(sample(emd=20000, tender_fee='1500.50', duration='6 months'), BASE, FORMATS['detailed'])
        for line in ('EMD: ₹20,000', 'Tender Fee: ₹1,500.50', 'Work Duration: 6 months',
                     'Official Tender:\nhttps://cdn.s3waas.gov.in/x/111.pdf'):
            self.assertIn(line, text)

    def test_unsafe_official_link_is_dropped(self):
        text = share_text(sample(document='javascript:alert(1)'), BASE, FORMATS['detailed'])
        self.assertNotIn('javascript', text)
        self.assertNotIn('Official Tender:', text)

    def test_closed_status_is_shown(self):
        self.assertIn('Status: Closed', share_text(sample(status='Closed'), BASE))

    def test_private_fields_never_shared(self):
        text = share_text(sample(note='private note', user_email='a@b.test', token='secret'), BASE, FORMATS['detailed'])
        for secret in ('private note', 'a@b.test', 'secret'):
            self.assertNotIn(secret, text)

    def test_bulk_text(self):
        text = bulk_text([sample(), sample(id='222', title='Second')], BASE)
        self.assertTrue(text.startswith('TENDERGURU | 2 TENDERS'))
        self.assertIn(BASE + '/tenders/222', text)


class ChannelTests(unittest.TestCase):
    def test_whatsapp_encoding_round_trips(self):
        text = share_text(sample(title='Supply & fitting: "pipes" ₹ 100% #1'), BASE)
        link = channels(text, BASE + '/tenders/111')['whatsapp']
        self.assertEqual(unquote(urlparse(link).query[len('text='):]), text)
        self.assertNotIn('\n', link)

    def test_telegram_and_email(self):
        links = channels('hello world', BASE + '/tenders/1')
        self.assertEqual(parse_qs(urlparse(links['telegram']).query)['url'], [BASE + '/tenders/1'])
        self.assertTrue(links['email'].startswith('mailto:?subject='))

    def test_whatsapp_omitted_when_message_too_long(self):
        self.assertIsNone(channels('x' * 5000)['whatsapp'])


class OpenGraphTests(unittest.TestCase):
    HTML = '<html><head><title>Old</title><meta name="description" content="old"></head><body></body></html>'

    def test_tags_and_escaping(self):
        tender = sample(title='<script>alert(1)</script> "quoted"', status='Open')
        html = with_social_tags(self.HTML, tender, BASE)
        self.assertNotIn('<script>', html)
        self.assertIn('property="og:title"', html)
        self.assertIn('rel="canonical" href="' + BASE + '/tenders/111"', html)
        self.assertNotIn('Old', html)
        self.assertEqual(html.count('<title>'), 1)
        self.assertIn('Estimated Budget ₹10,00,000', html)


class SharingApiTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/test.db',
                                                       'TENDERGURU_PUBLIC_URL': BASE}))
        self.enterContext(mock.patch('services.api.catalog.today', return_value=date(2026, 12, 10)))
        self.client = self.enterContext(TestClient(app))
        self.rows = self.client.get('/api/tenders').json()

    def add_tender(self, **fields):
        row = {**self.rows[0], 'id': fields.pop('id'), **fields}
        with catalog.connect() as db:
            db.execute('INSERT INTO tenders VALUES (?,?)', (row['id'], json.dumps(row)))
        return row

    def test_share_endpoint_is_public_and_uses_real_data(self):
        row = self.rows[0]
        body = self.client.get(f"/api/tenders/{row['id']}/share").json()
        self.assertIn(row['title'], body['text'])
        self.assertIn(row['reference'], body['text'])
        self.assertEqual(body['url'], f"{BASE}/tenders/{row['id']}")
        self.assertTrue(body['channels']['whatsapp'].startswith('https://wa.me/?text='))
        self.assertNotIn('EMD:', body['text'])

    def test_custom_fields_validated(self):
        row = self.rows[0]
        ok = self.client.get(f"/api/tenders/{row['id']}/share?format=custom&fields=title,link").json()
        self.assertEqual(ok['fields'], ['title', 'link'])
        self.assertNotIn('Department:', ok['text'])
        for bad in ('', 'password', 'title,notes'):
            self.assertEqual(self.client.get(f"/api/tenders/{row['id']}/share?format=custom&fields={bad}").status_code, 422)
        self.assertEqual(self.client.get('/api/tenders/missing/share').status_code, 404)

    def test_bulk_share(self):
        ids = [row['id'] for row in self.rows[:3]]
        body = self.client.post('/api/share/bulk', json={'ids': ids + ids[:1]}).json()
        self.assertEqual(body['count'], 3)
        for tender_id in ids:
            self.assertIn('/tenders/' + tender_id, body['text'])
        self.assertEqual(self.client.post('/api/share/bulk', json={'ids': []}).status_code, 422)
        self.assertEqual(self.client.post('/api/share/bulk', json={'ids': [str(n) for n in range(21)]}).status_code, 422)
        self.assertEqual(self.client.post('/api/share/bulk', json={'ids': ['missing']}).status_code, 404)

    def test_public_page_has_open_graph_without_login(self):
        row = self.rows[0]
        response = self.client.get('/tenders/' + row['id'])
        self.assertEqual(response.status_code, 200)
        self.assertIn('property="og:title"', response.text)
        self.assertIn(f'href="{BASE}/tenders/{row["id"]}"', response.text)
        self.assertEqual(self.client.get('/tenders/missing').status_code, 404)

    def test_expired_tender_link_still_works_and_shows_status(self):
        row = self.rows[0]
        with mock.patch('services.api.catalog.today', return_value=date(2027, 6, 1)):
            page = self.client.get('/tenders/' + row['id'])
            self.assertEqual(page.status_code, 200)
            self.assertIn('Status Closed', page.text)
            self.assertIn('Status: Closed', self.client.get(f"/api/tenders/{row['id']}/share").json()['text'])

    def test_cancelled_notice_status_flows_to_share(self):
        row = self.add_tender(id='cancel-1', notice_type='Cancellation notice')
        self.assertIn('Status: Cancellation notice', self.client.get(f"/api/tenders/{row['id']}/share").json()['text'])

    def test_estimated_label_in_share_for_emd_tender(self):
        row = self.add_tender(id='emd-1', emd=20000)
        text = self.client.get(f"/api/tenders/{row['id']}/share?format=detailed").json()['text']
        self.assertIn('Budget: ₹10,00,000 (Estimated from EMD', text)
        self.assertIn('EMD: ₹20,000', text)

    def test_share_requires_no_cookies_and_leaks_none(self):
        row = self.rows[0]
        body = self.client.get(f"/api/tenders/{row['id']}/share", headers={'Cookie': 'tg_session=abc'}).text
        self.assertNotIn('abc', body)
        self.assertNotIn('tg_session', body)


class FilterTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/test.db'}))
        self.enterContext(mock.patch('services.api.catalog.today', return_value=date(2026, 12, 10)))
        self.enterContext(mock.patch('services.api.main.today', return_value=date(2026, 12, 10)))
        self.client = self.enterContext(TestClient(app))
        base = self.client.get('/api/tenders').json()[0]
        with catalog.connect() as db:
            for key, extra in {'a': dict(emd=0, district='Kolkata', opens='2026-12-10', closes='2026-12-11'),
                               'b': dict(emd=5000, district='Purulia', opens='2026-12-01', closes='2026-12-30'),
                               'c': dict(emd=250000, district='Howrah', opens='2026-12-09', closes='2026-12-20')}.items():
                row = {**base, 'id': 'f-' + key, **extra}
                db.execute('INSERT INTO tenders VALUES (?,?)', (row['id'], json.dumps(row)))

    def ids(self, query):
        response = self.client.get('/api/tenders?' + query)
        self.assertEqual(response.status_code, 200, response.text)
        return {row['id'] for row in response.json()}

    def test_multi_district_and_aliases(self):
        self.assertEqual(self.ids('district=Kolkata,Purulia'), {'f-a', 'f-b'})
        self.assertEqual(self.ids('district=Calcutta'), {'f-a'})
        self.assertEqual(self.ids('district=Atlantis'), set())

    def test_published_within(self):
        self.assertEqual(self.ids('district=Kolkata,Purulia,Howrah&published_within=0'), {'f-a'})
        self.assertEqual(self.ids('district=Kolkata,Purulia,Howrah&published_within=1'), {'f-a', 'f-c'})

    def test_closing_within(self):
        self.assertEqual(self.ids('district=Kolkata,Purulia,Howrah&closing_within=1'), {'f-a'})
        self.assertEqual(self.ids('district=Kolkata,Purulia,Howrah&closing_within=10'), {'f-a', 'f-c'})

    def test_emd_filters(self):
        scope = 'district=Kolkata,Purulia,Howrah&'
        self.assertEqual(self.ids(scope + 'zero_emd=true'), {'f-a'})
        self.assertEqual(self.ids(scope + 'emd_min=1000&emd_max=10000'), {'f-b'})
        self.assertEqual(self.ids(scope + 'emd_min=1'), {'f-b', 'f-c'})

    def test_invalid_ranges_rejected(self):
        for query in ('emd_min=5&emd_max=1', 'emd_min=-1', 'published_within=-1', 'closing_within=abc'):
            self.assertEqual(self.client.get('/api/tenders?' + query).status_code, 422, query)

    def test_combined_filters(self):
        self.assertEqual(self.ids('district=Howrah,Purulia&emd_min=1000&closing_within=10'), {'f-c'})


if __name__ == '__main__':
    unittest.main()
