import os
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from services.api.main import app


class CacheHeaderTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db', 'ANTHROPIC_API_KEY': ''}))
        self.client = self.enterContext(TestClient(app))

    def test_pages_and_scripts_are_revalidated_so_a_deploy_is_seen_at_once(self):
        for path in ('/', '/admin', '/awards', '/assets/app.js', '/assets/style.css'):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            self.assertEqual(response.headers['cache-control'], 'no-cache', path)

    def test_unchanged_assets_answer_304_when_revalidated(self):
        first = self.client.get('/assets/app.js')
        etag = first.headers.get('etag')
        self.assertTrue(etag)
        again = self.client.get('/assets/app.js', headers={'If-None-Match': etag})
        self.assertEqual(again.status_code, 304)
        self.assertEqual(again.headers['cache-control'], 'no-cache')

    def test_api_responses_are_still_never_stored(self):
        for path in ('/api/health', '/api/tenders', '/api/metadata'):
            self.assertEqual(self.client.get(path).headers['cache-control'], 'no-store', path)


if __name__ == '__main__':
    unittest.main()
