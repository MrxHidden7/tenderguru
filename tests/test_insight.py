import json
import os
import tempfile
import unittest
from datetime import date
from unittest import mock

from fastapi.testclient import TestClient

from services.api import insight
from services.api.catalog import connect, decorate
from services.api.import_bankura import store_rows
from services.api.main import app


def make(id, title, district='Bankura', department='PWD', closes='2027-03-01', categories=('roads',), **extra):
    row = dict(id=id, title=title, district=district, department=department, opens='2027-01-01', closes=closes, reference='REF ' + id,
               document='https://example.test/' + id + '.pdf', categories=list(categories), work_types=['Roads'], status='Open',
               budget={'label': 'Budget Not Disclosed', 'amount': None}, notice_type='Tender notice')
    return row | extra


class PureTests(unittest.TestCase):
    TODAY = date(2027, 2, 1)

    def test_relevance_prefers_the_notice_that_is_about_the_query(self):
        rows = [make('a', 'Repair of rural road at Khatra'), make('b', 'Supply of office furniture'),
                make('c', 'Road road road construction, Khatra block road')]
        scores = insight.relevance(rows, 'road khatra')
        self.assertNotIn('b', scores)
        self.assertGreater(scores['c'], scores['a'])
        self.assertEqual(insight.relevance(rows, 'the of'), {})  # only stop words
        self.assertEqual(insight.relevance([], 'road'), {})

    def test_similar_needs_a_real_overlap_and_puts_closed_last(self):
        target = make('t', 'Construction of culvert at Onda')
        rows = [target,
                make('same', 'Culvert repair at Onda block', closes='2027-04-01'),
                make('closed', 'Culvert construction Onda', closes='2026-12-01'),
                make('other-district-only', 'Hospital furniture supply', department='Health', categories=('supply',), district='Bankura'),
                make('award', 'Culvert award Onda', notice_type='Award notice')]
        found = insight.similar(target, rows, self.TODAY)
        ids = [item['tender']['id'] for item in found]
        self.assertEqual(ids, ['same', 'closed'])
        self.assertIn('same work type', found[0]['why'])
        self.assertNotIn('t', ids)

    def test_compare_notes_are_factual(self):
        a = make('a', 'A', closes='2027-03-10', budget={'label': 'Official Budget', 'amount': '500000'}, emd=10000)
        b = make('b', 'B', closes='2027-02-20', budget={'label': 'Estimated Budget', 'amount': '300000'})
        c = make('c', 'C', budget={'label': 'Budget Not Disclosed', 'amount': None})
        result = insight.compare([a, b, c], self.TODAY)
        rows = {r['label']: r['values'] for r in result['rows']}
        self.assertEqual(rows['EMD'], ['₹10,000', 'Not stated in the listing', 'Not stated in the listing'])
        self.assertIn('19 days left', rows['Listing closes'][1])
        kinds = {n['kind']: n for n in result['notes']}
        self.assertEqual(kinds['earliest_close']['tender_id'], 'b')
        self.assertEqual(kinds['lowest_budget']['tender_id'], 'b')
        self.assertIn('mix official and estimated', kinds['lowest_budget']['text'])
        self.assertIn('1 of 3', kinds['undisclosed']['text'])


class ApiTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db', 'ANTHROPIC_API_KEY': ''}))
        self.client = self.enterContext(TestClient(app))
        self.rows = self.client.get('/api/tenders').json()

    def test_compare_endpoint(self):
        ids = ','.join(r['id'] for r in self.rows[:3])
        body = self.client.get('/api/compare', params={'ids': ids}).json()
        self.assertEqual(len(body['tenders']), 3)
        self.assertTrue(all(len(r['values']) == 3 for r in body['rows']))
        self.assertEqual(self.client.get('/api/compare', params={'ids': self.rows[0]['id']}).status_code, 422)
        self.assertEqual(self.client.get('/api/compare', params={'ids': ','.join(r['id'] for r in self.rows[:5])}).status_code, 422)
        self.assertEqual(self.client.get('/api/compare', params={'ids': self.rows[0]['id'] + ',nope'}).status_code, 404)
        self.assertEqual(self.client.get('/api/compare', params={'ids': self.rows[0]['id'] + ',' + self.rows[0]['id']}).status_code, 422)  # duplicates collapse

    def test_relevance_sort_orders_but_does_not_filter(self):
        plain = {r['id'] for r in self.client.get('/api/tenders', params={'q': 'Development'}).json()}
        ranked = self.client.get('/api/tenders', params={'q': 'Development', 'sort': 'relevance'}).json()
        self.assertEqual({r['id'] for r in ranked}, plain)
        self.assertEqual(self.client.get('/api/tenders', params={'sort': 'relevance'}).status_code, 200)  # no query: falls back to closing order
        self.assertEqual(self.client.get('/api/tenders.csv', params={'q': 'Development', 'sort': 'relevance'}).status_code, 200)

    def test_closing_sort_puts_notices_still_open_first(self):
        with mock.patch('services.api.main.today', return_value=date(2026, 12, 20)):
            closes = [r['closes'] for r in self.client.get('/api/tenders').json()]
            latest = [r['opens'] for r in self.client.get('/api/tenders', params={'sort': 'latest'}).json()]
        still_open = [c for c in closes if c >= '2026-12-20']
        past = [c for c in closes if c < '2026-12-20']
        self.assertTrue(still_open and past, 'fixture should have both open and past deadlines on this date')
        self.assertEqual(closes, still_open + past)
        self.assertEqual(still_open, sorted(still_open))
        self.assertEqual(past, sorted(past, reverse=True))
        self.assertEqual(latest, sorted(latest, reverse=True))

    def test_similar_and_changes_endpoints(self):
        target = self.rows[0]['id']
        self.assertEqual(self.client.get(f'/api/tenders/{target}/similar').status_code, 200)
        self.assertEqual(self.client.get('/api/tenders/nope/similar').status_code, 404)
        self.assertEqual(self.client.get(f'/api/tenders/{target}/changes').json(), [])
        with connect() as db:
            row = json.loads(db.execute('SELECT data FROM tenders WHERE id=?', (target,)).fetchone()[0])
            store_rows(db, [dict(row, checked='2026-12-12', closes='2027-05-05', title='Corrected title')])
        changes = self.client.get(f'/api/tenders/{target}/changes').json()
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]['changes']['closes']['now'], '2027-05-05')
        self.assertNotIn('category', changes[0]['changes'])
        self.assertEqual(self.client.get('/api/tenders/nope/changes').status_code, 404)

    def test_the_compare_page_is_served(self):
        self.assertEqual(self.client.get('/compare').status_code, 200)


if __name__ == '__main__':
    unittest.main()
