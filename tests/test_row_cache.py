import json
import os
import tempfile
import time
import unittest
from datetime import date, timedelta
from unittest import mock

from fastapi.testclient import TestClient

from services.api import catalog
from services.api.catalog import connect, decorated_rows
from services.api.main import app


class RowCacheTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db',
                                                       'ANTHROPIC_API_KEY': ''}))
        self.client = self.enterContext(TestClient(app))
        catalog._decorated.update(key=None, rows=None)

    def settle(self):
        time.sleep(catalog.SETTLE_SECONDS + 0.05)

    def test_settled_data_is_served_from_memory_not_rebuilt(self):
        self.settle()
        first = decorated_rows()
        self.assertIs(decorated_rows(), first)

    def test_a_change_made_by_anyone_shows_up_on_the_next_request(self):
        self.settle()
        before = self.client.get('/api/tenders').json()
        target = before[0]
        with connect() as db:
            data = json.loads(db.execute('SELECT data FROM tenders WHERE id=?', (target['id'],)).fetchone()[0])
            data['title'] = 'Renamed by another writer'
            db.execute('UPDATE tenders SET data=? WHERE id=?', (json.dumps(data), target['id']))
        found = {row['id']: row['title'] for row in self.client.get('/api/tenders').json()}
        self.assertEqual(found[target['id']], 'Renamed by another writer')

    def test_a_same_size_edit_made_straight_after_a_read_is_not_missed(self):
        """The racy case: read, then change with the same length of data inside one file-time tick."""
        self.settle()
        target = self.client.get('/api/tenders').json()[0]
        for text in ('AAAA', 'BBBB', 'CCCC'):
            with connect() as db:
                data = json.loads(db.execute('SELECT data FROM tenders WHERE id=?', (target['id'],)).fetchone()[0])
                data['title'] = text
                db.execute('UPDATE tenders SET data=? WHERE id=?', (json.dumps(data), target['id']))
            seen = {row['id']: row['title'] for row in self.client.get('/api/tenders').json()}
            self.assertEqual(seen[target['id']], text)

    def test_status_follows_the_calendar_not_the_cache(self):
        self.settle()
        today = catalog.today()
        open_now = [row['id'] for row in self.client.get('/api/tenders?status=Open').json()]
        with mock.patch('services.api.catalog.today', return_value=today + timedelta(days=400)):
            later = [row['id'] for row in self.client.get('/api/tenders?status=Open').json()]
        self.assertTrue(open_now)
        self.assertEqual(later, [])
        self.assertEqual([row['id'] for row in self.client.get('/api/tenders?status=Open').json()], open_now)

    def test_a_different_database_is_never_answered_from_anothers_cache(self):
        self.settle()
        self.assertTrue(self.client.get('/api/tenders').json())
        other = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(other.cleanup)
        with mock.patch.dict(os.environ, {'TENDERGURU_DB': other.name + '/other.db'}):
            catalog.initialize()
            with connect() as db:
                db.execute('DELETE FROM tenders')
            self.settle()
            self.assertEqual(decorated_rows(), [])

    def test_direct_json_is_identical_to_what_the_framework_would_have_sent(self):
        from fastapi.encoders import jsonable_encoder
        from starlette.requests import Request
        from services.api.main import tenders
        stub = Request({'type': 'http', 'headers': [], 'query_string': b'', 'method': 'GET', 'path': '/', 'server': ('t', 80), 'scheme': 'http'})
        for query, kwargs in (('', {}), ('?status=Open', {'status': 'Open'}), ('?q=Goalbari', {'q': 'Goalbari'})):
            response = self.client.get('/api/tenders' + query)
            self.assertEqual(response.headers['content-type'], 'application/json')
            self.assertEqual(response.json(), jsonable_encoder(tenders.raw(stub, **kwargs)))
        self.assertIn('Cache-Control', {key.title() for key in self.client.get('/api/tenders').headers})

    def test_saved_filter_still_returns_only_the_users_own_tenders(self):
        self.client.post('/api/session/signup', json={'email': 'cache@example.test', 'password': 'a long enough passphrase'})
        tender = self.client.get('/api/tenders').json()[0]['id']
        self.client.put(f'/api/saved/{tender}')
        self.assertEqual([row['id'] for row in self.client.get('/api/tenders?saved=true').json()], [tender])


if __name__ == '__main__':
    unittest.main()
