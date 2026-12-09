import os
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from services.api import ratelimit
from services.api.main import app

CREDENTIALS = {'email': 'limit@example.com', 'password': 'a-long-enough-password'}


class RateLimitTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_DB': folder.name + '/t.db', 'ANTHROPIC_API_KEY': '',
                                                       'TENDERGURU_RATE_LIMIT': 'on'}))
        ratelimit.reset()
        self.addCleanup(ratelimit.reset)
        self.client = self.enterContext(TestClient(app))

    def test_repeated_logins_are_stopped_with_retry_after(self):
        codes = [self.client.post('/api/session/login', json=CREDENTIALS).status_code for _ in range(12)]
        self.assertEqual(codes[:10], [401] * 10)
        self.assertEqual(codes[10:], [429, 429])
        blocked = self.client.post('/api/session/login', json=CREDENTIALS)
        self.assertGreaterEqual(int(blocked.headers['retry-after']), 1)
        self.assertEqual(blocked.headers['cache-control'], 'no-store')

    def test_each_client_has_its_own_allowance(self):
        for _ in range(10):
            self.client.post('/api/session/login', json=CREDENTIALS, headers={'X-Forwarded-For': '1.1.1.1'})
        again = self.client.post('/api/session/login', json=CREDENTIALS, headers={'X-Forwarded-For': '1.1.1.1'})
        other = self.client.post('/api/session/login', json=CREDENTIALS, headers={'X-Forwarded-For': '2.2.2.2'})
        self.assertEqual((again.status_code, other.status_code), (429, 401))

    def test_the_last_forwarded_address_is_the_client_so_it_cannot_be_forged(self):
        # a caller can prepend anything; the balancer appends the real address last
        for index in range(10):
            self.client.post('/api/session/login', json=CREDENTIALS,
                             headers={'X-Forwarded-For': f'9.9.9.{index}, 3.3.3.3'})
        blocked = self.client.post('/api/session/login', json=CREDENTIALS,
                                   headers={'X-Forwarded-For': '8.8.8.8, 3.3.3.3'})
        self.assertEqual(blocked.status_code, 429)

    def test_window_slides_so_waiting_restores_access(self):
        class Fake:
            method = 'POST'
            client = type('C', (), {'host': 'x'})()
            headers = {}
            url = type('U', (), {'path': '/api/session/login'})()
        results = [ratelimit.check(Fake, now=float(second)) for second in range(10)]
        self.assertEqual(results, [None] * 10)
        self.assertIsNotNone(ratelimit.check(Fake, now=10.0))
        self.assertIsNone(ratelimit.check(Fake, now=400.0))

    def test_health_check_and_pages_are_never_limited(self):
        for _ in range(700):
            self.assertEqual(self.client.get('/api/health').status_code, 200)
        for _ in range(20):
            self.assertEqual(self.client.get('/').status_code, 200)

    def test_can_be_switched_off(self):
        with mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off'}):
            codes = {self.client.post('/api/session/login', json=CREDENTIALS).status_code for _ in range(15)}
        self.assertEqual(codes, {401})


if __name__ == '__main__':
    unittest.main()
