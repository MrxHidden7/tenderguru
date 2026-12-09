import os
import tempfile
import time
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from services.api import accounts, ratelimit
from services.api.catalog import connect
from services.api.main import app

REAL_SEND = accounts.send
EMAIL, PASSWORD, NEW = 'reset@example.com', 'the-first-password-1', 'the-second-password-2'


class AccountTokenTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_DB': folder.name + '/t.db', 'ANTHROPIC_API_KEY': '',
                                                       'TENDERGURU_RATE_LIMIT': 'off'}))
        self.sent = []
        self.enterContext(mock.patch.object(accounts, 'send', lambda to, subject, body: self.sent.append((to, subject, body)) or True))
        self.client = self.enterContext(TestClient(app))
        self.client.post('/api/session/signup', json={'email': EMAIL, 'password': PASSWORD})
        self.client.delete('/api/session')

    def token_from_mail(self):
        body = self.sent[-1][2]
        return body.split('?', 1)[1].split('=', 1)[1].split()[0]

    def test_reset_changes_the_password_signs_everyone_out_and_works_once(self):
        other = TestClient(app)  # a second device, signed in with the old password
        other.post('/api/session/login', json={'email': EMAIL, 'password': PASSWORD})
        self.assertEqual(other.get('/api/session').json()['email'], EMAIL)
        reply = self.client.post('/api/account/password-reset', json={'email': EMAIL})
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(self.sent[-1][0], EMAIL)
        self.assertIn('/?reset=', self.sent[-1][2])
        token = self.token_from_mail()
        done = self.client.post('/api/account/password-reset/confirm', json={'token': token, 'password': NEW})
        self.assertEqual(done.status_code, 200)
        self.assertIsNone(other.get('/api/session').json()['email'])
        self.assertEqual(self.client.post('/api/session/login', json={'email': EMAIL, 'password': PASSWORD}).status_code, 401)
        self.assertEqual(self.client.post('/api/session/login', json={'email': EMAIL, 'password': NEW}).status_code, 200)
        again = self.client.post('/api/account/password-reset/confirm', json={'token': token, 'password': 'a-third-password-333'})
        self.assertEqual(again.status_code, 400)

    def test_unknown_email_gets_the_same_answer_and_no_mail(self):
        known = self.client.post('/api/account/password-reset', json={'email': EMAIL}).json()
        count = len(self.sent)
        unknown = self.client.post('/api/account/password-reset', json={'email': 'nobody@example.com'}).json()
        self.assertEqual(known, unknown)
        self.assertEqual(len(self.sent), count)

    def test_expired_wrong_and_short_password_are_refused(self):
        with connect() as db:
            account_id = db.execute('SELECT id FROM users').fetchone()[0]
            token = accounts.issue(db, account_id, accounts.RESET, now=time.time() - 7200)
        expired = self.client.post('/api/account/password-reset/confirm', json={'token': token, 'password': NEW})
        self.assertEqual(expired.status_code, 400)
        wrong = self.client.post('/api/account/password-reset/confirm', json={'token': 'x' * 43, 'password': NEW})
        self.assertEqual(wrong.status_code, 400)
        self.client.post('/api/account/password-reset', json={'email': EMAIL})
        short = self.client.post('/api/account/password-reset/confirm', json={'token': self.token_from_mail(), 'password': 'short'})
        self.assertEqual(short.status_code, 422)

    def test_a_new_request_replaces_the_earlier_link(self):
        self.client.post('/api/account/password-reset', json={'email': EMAIL})
        first = self.token_from_mail()
        self.client.post('/api/account/password-reset', json={'email': EMAIL})
        second = self.token_from_mail()
        self.assertNotEqual(first, second)
        self.assertEqual(self.client.post('/api/account/password-reset/confirm', json={'token': first, 'password': NEW}).status_code, 400)
        self.assertEqual(self.client.post('/api/account/password-reset/confirm', json={'token': second, 'password': NEW}).status_code, 200)

    def test_tokens_are_stored_hashed(self):
        self.client.post('/api/account/password-reset', json={'email': EMAIL})
        token = self.token_from_mail()
        with connect() as db:
            stored = [row[0] for row in db.execute('SELECT digest FROM account_tokens')]
        self.assertNotIn(token, stored)

    def test_a_reset_token_cannot_verify_an_email_and_the_other_way_round(self):
        self.client.post('/api/account/password-reset', json={'email': EMAIL})
        self.assertEqual(self.client.post('/api/account/verify-email/confirm', json={'token': self.token_from_mail()}).status_code, 400)

    def test_email_verification_flow(self):
        self.assertEqual(self.client.post('/api/account/verify-email').status_code, 401)
        self.client.post('/api/session/login', json={'email': EMAIL, 'password': PASSWORD})
        self.assertFalse(self.client.get('/api/session').json()['verified'])
        self.assertEqual(self.client.post('/api/account/verify-email').json(), {'verified': False, 'sent': True})
        token = self.token_from_mail()
        self.assertEqual(self.client.post('/api/account/verify-email/confirm', json={'token': token}).json(), {'verified': True})
        self.assertTrue(self.client.get('/api/session').json()['verified'])
        self.assertEqual(self.client.post('/api/account/verify-email').json(), {'verified': True, 'sent': False})

    def test_without_mail_configured_nothing_is_sent_and_the_request_still_succeeds(self):
        with mock.patch.dict(os.environ, {'TENDERGURU_SMTP_HOST': ''}):
            self.assertFalse(accounts.configured())
            self.assertFalse(REAL_SEND('a@example.com', 's', 'b'))
            self.assertEqual(self.client.post('/api/account/password-reset', json={'email': EMAIL}).status_code, 200)

    def test_account_endpoints_share_the_sign_in_rate_limit(self):
        ratelimit.reset()
        with mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'on'}):
            codes = [self.client.post('/api/account/password-reset', json={'email': EMAIL}).status_code for _ in range(12)]
        ratelimit.reset()
        self.assertEqual(codes[:10], [200] * 10)
        self.assertEqual(codes[10:], [429, 429])


if __name__ == '__main__':
    unittest.main()
