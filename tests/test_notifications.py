import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest import mock

from fastapi.testclient import TestClient

from services.api import accounts, notifications
from services.api.catalog import connect, today
from services.api.main import app

EMAIL, PASSWORD = 'notify@example.com', 'a-long-enough-password'


class NotificationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_DB': folder.name + '/t.db', 'ANTHROPIC_API_KEY': '',
                                                       'TENDERGURU_RATE_LIMIT': 'off'}))
        self.mail = []
        self.enterContext(mock.patch.object(accounts, 'send', lambda to, subject, body: self.mail.append((to, subject, body)) or True))
        self.client = self.enterContext(TestClient(app))
        self.client.post('/api/session/signup', json={'email': EMAIL, 'password': PASSWORD})
        with connect() as db:
            self.user = db.execute('SELECT id FROM users').fetchone()[0]
            db.execute('DELETE FROM tenders')
        self.add('soon', 2)
        self.add('later', 10)
        self.add('past', -1)
        self.add('cancelled', 2, notice_type='Cancellation notice')
        self.add('untracked', 1)

    def add(self, name, days, notice_type='Tender notice', track=True):
        row = {'id': name, 'title': f'Tender {name}', 'district': 'Bankura', 'authority': 'A', 'reference': 'R',
               'opens': (today() - timedelta(days=20)).isoformat(), 'closes': (today() + timedelta(days=days)).isoformat(),
               'department': 'D', 'document': 'http://x', 'source': 'http://x', 'checked': today().isoformat(),
               'notice_type': notice_type}
        with connect() as db:
            db.execute('INSERT INTO tenders VALUES (?,?)', (name, json.dumps(row)))
            if track and name != 'untracked':
                db.execute('INSERT INTO saved VALUES (?,?)', (self.user, name))

    def opt_in(self, verified=True):
        self.client.put('/api/notifications', json={'email_deadlines': True, 'days': 3})
        if verified:
            with connect() as db:
                accounts.mark_verified(db, self.user)

    def test_preferences_default_off_and_round_trip(self):
        self.assertEqual(self.client.get('/api/notifications').json(), {'email_deadlines': False, 'days': 3, 'verified': False})
        self.client.put('/api/notifications', json={'email_deadlines': True, 'days': 5})
        self.assertEqual(self.client.get('/api/notifications').json()['days'], 5)
        self.assertEqual(self.client.put('/api/notifications', json={'email_deadlines': True, 'days': 99}).status_code, 422)

    def test_preferences_need_a_signed_in_user(self):
        self.client.delete('/api/session')
        self.assertEqual(self.client.get('/api/notifications').status_code, 401)

    def test_only_open_tender_notices_closing_within_the_window_are_included(self):
        with connect() as db:
            ids = [r['id'] for r in notifications.due(db, self.user, 3, today())]
        self.assertEqual(ids, ['soon'])

    def test_a_confirmed_opted_in_user_gets_one_email_and_not_a_repeat(self):
        self.opt_in()
        first = notifications.run(base='https://example.test')
        self.assertEqual((first['emails'], first['tenders']), (1, 1))
        to, subject, body = self.mail[0]
        self.assertEqual(to, EMAIL)
        self.assertIn('Tender soon', body)
        self.assertIn('https://example.test/tenders/soon', body)
        self.assertIn('can differ from the real bid deadline', body)
        self.assertNotIn('Tender later', body)
        second = notifications.run(base='https://example.test')
        self.assertEqual(second['emails'], 0)
        self.assertEqual(len(self.mail), 1)

    def test_unconfirmed_address_is_never_mailed(self):
        self.opt_in(verified=False)
        result = notifications.run()
        self.assertEqual((result['emails'], result['skipped_unverified']), (0, 1))
        self.assertEqual(self.mail, [])

    def test_users_who_did_not_opt_in_are_not_mailed(self):
        with connect() as db:
            accounts.mark_verified(db, self.user)
        self.assertEqual(notifications.run()['emails'], 0)

    def test_failed_send_is_retried_next_run(self):
        self.opt_in()
        with mock.patch.object(accounts, 'send', lambda *a: False):
            self.assertEqual(notifications.run()['failed'], 1)
        self.assertEqual(notifications.run()['emails'], 1)

    def test_changed_closing_date_is_announced_again(self):
        self.opt_in()
        notifications.run()
        with connect() as db:
            data = json.loads(db.execute("SELECT data FROM tenders WHERE id='soon'").fetchone()[0])
            data['closes'] = (today() + timedelta(days=1)).isoformat()
            db.execute("UPDATE tenders SET data=? WHERE id='soon'", (json.dumps(data),))
        self.assertEqual(notifications.run()['emails'], 1)

    def test_command_line_refuses_to_run_without_mail_set_up(self):
        with mock.patch.dict(os.environ, {'TENDERGURU_SMTP_HOST': ''}):
            self.assertEqual(notifications.main(['send']), 1)


if __name__ == '__main__':
    unittest.main()
