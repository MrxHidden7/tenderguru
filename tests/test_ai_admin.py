import json
import os
import tempfile
import unittest
from datetime import date
from unittest import mock

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from services.api import ai, aiadmin, catalog
from services.api.main import app

PASSWORD = 'a test password for accounts'
KEY_A = 'sk-ant-api03-' + 'A' * 24 + 'wxyz'
KEY_B = 'sk-ant-api03-' + 'B' * 24 + 'q7r8'
OK = {'ok': True, 'model': 'claude-opus-5-5', 'milliseconds': 5, 'input_tokens': 10, 'output_tokens': 2}


class AdminBase(unittest.TestCase):
    master = True

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        env = {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/test.db', 'ANTHROPIC_API_KEY': '', 'TENDERGURU_MASTER_KEY': ''}
        if self.master:
            env['TENDERGURU_MASTER_KEY'] = Fernet.generate_key().decode()
        self.enterContext(mock.patch.dict(os.environ, env))
        for target in ('services.api.catalog.today', 'services.api.ai.today', 'services.api.aiadmin.today', 'services.api.main.today'):
            self.enterContext(mock.patch(target, return_value=date(2026, 12, 10)))
        self.addCleanup(ai.set_provider, None)
        self.client = self.enterContext(TestClient(app))
        self.client.post('/api/session/signup', json=dict(email='admin@example.test', password=PASSWORD))
        self.user = self.enterContext(TestClient(app))
        self.user.post('/api/session/signup', json=dict(email='user@example.test', password=PASSWORD))
        with catalog.connect() as db:
            db.execute("INSERT INTO admins SELECT id FROM users WHERE email='admin@example.test'")

    def ledger(self, feature='chat', model='claude-opus-5-5', cost='0.5', tokens=1000, status='settled', day='2026-12-10', created=None, user=1):
        with catalog.connect() as db:
            db.execute('INSERT INTO ai_ledger (user_id,day,feature,model,status,reserved_usd,cost_usd,input_tokens,output_tokens,cache_read_tokens,created_at) '
                       'VALUES (?,?,?,?,?,?,?,?,?,0,?)', (user, day, feature, model, status, cost, cost if status == 'settled' else None, tokens, 0,
                                                          created or ai.now()))

    def put_key(self, role='primary', key=KEY_A, version=0, password=PASSWORD):
        return self.client.put('/api/admin/ai/keys/' + role, json={'key': key, 'password': password, 'expected_version': version})


class AccessAndSettingsTests(AdminBase):
    def test_everything_needs_an_operator(self):
        calls = [('get', '/api/admin/ai', None), ('put', '/api/admin/ai', {'enabled': False}), ('post', '/api/admin/ai/test', {}),
                 ('put', '/api/admin/ai/keys/primary', {'key': KEY_A, 'password': PASSWORD, 'expected_version': 0}),
                 ('post', '/api/admin/ai/keys/primary/revoke', {'password': PASSWORD, 'expected_version': 1}),
                 ('get', '/api/admin/ai/usage', None), ('get', '/api/admin/audit', None)]
        anonymous = self.enterContext(TestClient(app))
        for method, path, body in calls:
            for client, expected in ((anonymous, 401), (self.user, 403)):
                response = getattr(client, method)(path, **({'json': body} if body is not None else {}))
                self.assertEqual(response.status_code, expected, (method, path, expected))

    def test_settings_roundtrip_and_audit(self):
        response = self.client.put('/api/admin/ai', json={
            'monthly_usd_limit': '40', 'daily_token_limit': 500000, 'model': 'claude-sonnet-5-5',
            'features': {'chat': False}, 'feature_daily_calls': {'tender_analysis': 3}})
        self.assertEqual(response.status_code, 200, response.text)
        state = response.json()
        self.assertEqual((state['monthly_usd_limit'], state['daily_token_limit'], state['model']), ('40', 500000, 'claude-sonnet-5-5'))
        self.assertEqual(state['features'], {'tender_analysis': True, 'chat': False, 'document_reading': True})
        self.assertEqual(state['feature_daily_calls']['tender_analysis'], 3)
        self.assertIn('claude-opus-5-5', state['models'])
        entry = self.client.get('/api/admin/audit').json()[0]
        self.assertEqual((entry['actor'], entry['action']), ('admin@example.test', 'settings_changed'))
        self.assertEqual(entry['detail']['model'], {'from': 'claude-opus-5-5', 'to': 'claude-sonnet-5-5'})
        self.assertEqual(ai.model_name(), 'claude-sonnet-5-5')

    def test_invalid_settings_are_rejected(self):
        for body in ({'model': 'gpt-4'}, {'model': 'Bad Model!'}, {'daily_usd_limit': '-1'}, {'monthly_usd_limit': 'lots'},
                     {'features': {'chat': 'maybe'}}, {'features': {'nonsense': True}}, {'daily_token_limit': -5},
                     {'feature_daily_calls': {'chat': -1}}):
            self.assertEqual(self.client.put('/api/admin/ai', json=body).status_code, 422, body)
        self.assertEqual(self.client.get('/api/admin/audit').json(), [])


class LimitTests(AdminBase):
    def reserve(self, feature='chat', user=1):
        return ai.reserve(user, feature, 'claude-opus-5-5', ai.Decimal('0.01'))

    def test_monthly_limit_blocks_even_when_the_daily_one_has_room(self):
        self.client.put('/api/admin/ai', json={'daily_usd_limit': '50', 'monthly_usd_limit': '3'})
        self.ledger(cost='2.995', day='2026-12-02')
        with self.assertRaises(ai.AILimit) as caught:
            self.reserve()
        self.assertIn('monthly', caught.exception.message)
        self.ledger(cost='2.995', day='2026-11-20')  # last month does not count
        self.client.put('/api/admin/ai', json={'monthly_usd_limit': '4'})
        self.reserve()

    def test_one_feature_can_be_switched_off_alone(self):
        self.client.put('/api/admin/ai', json={'features': {'tender_analysis': False}})
        with self.assertRaises(ai.AIUnavailable):
            self.reserve('tender_analysis')
        self.reserve('chat')
        self.reserve('chat_step')
        self.client.put('/api/admin/ai', json={'features': {'chat': False}})
        with self.assertRaises(ai.AIUnavailable):
            self.reserve('chat_step')

    def test_per_feature_daily_call_limit(self):
        self.client.put('/api/admin/ai', json={'feature_daily_calls': {'chat': 2}, 'user_daily_calls': 50})
        self.reserve('chat', user=1)
        self.reserve('chat', user=2)
        with self.assertRaises(ai.AILimit):
            self.reserve('chat', user=1)
        self.reserve('tender_analysis')
        self.reserve('chat_step')  # tool rounds of an accepted turn are not blocked mid-conversation

    def test_daily_token_limit(self):
        self.client.put('/api/admin/ai', json={'daily_token_limit': 1500})
        self.ledger(tokens=1000)
        self.reserve()
        self.ledger(tokens=600)
        with self.assertRaises(ai.AILimit) as caught:
            self.reserve()
        self.assertIn('token', caught.exception.message)

    def test_operator_tests_do_not_use_up_a_users_allowance(self):
        self.client.put('/api/admin/ai', json={'user_daily_calls': 1})
        for _ in range(3):
            self.ledger(feature='admin_test')
        self.reserve('chat')

    def test_stale_reservations_are_released_and_fresh_ones_kept(self):
        self.ledger(status='reserved', cost='2', created='2020-01-01T00:00:00+00:00')
        self.ledger(status='reserved', cost='1')
        self.assertEqual(aiadmin.reconcile(), 1)
        with catalog.connect() as db:
            self.assertEqual(str(ai.spent_today(db)), '1')
        self.assertEqual(self.client.get('/api/admin/audit').json()[0]['action'], 'reservations_released')


class KeyTests(AdminBase):
    def test_without_a_master_key_nothing_is_stored_and_no_money_is_spent(self):
        with mock.patch.dict(os.environ, {'TENDERGURU_MASTER_KEY': ''}), \
                mock.patch.object(aiadmin, 'run_live_test', return_value=OK) as live:
            response = self.put_key()
        self.assertEqual(response.status_code, 409)
        self.assertIn('TENDERGURU_MASTER_KEY', response.json()['detail'])
        live.assert_not_called()

    def test_activation_needs_password_shape_and_a_passing_live_check(self):
        with mock.patch.object(aiadmin, 'run_live_test', return_value=OK) as live:
            self.assertEqual(self.put_key(password='wrong password entirely').status_code, 403)
            self.assertEqual(self.put_key(key='not-a-key').status_code, 422)
            live.assert_not_called()
        with mock.patch.object(aiadmin, 'run_live_test', side_effect=aiadmin.AdminError('Anthropic rejected this key.', 422)):
            self.assertEqual(self.put_key().status_code, 422)
        self.assertIsNone(self.client.get('/api/admin/ai').json()['keys']['primary'])
        with mock.patch.object(aiadmin, 'run_live_test', return_value=OK):
            response = self.put_key()
        self.assertEqual(response.status_code, 200, response.text)
        primary = response.json()['keys']['primary']
        self.assertEqual((primary['version'], primary['masked']), (1, 'sk-ant-…wxyz'))
        self.assertTrue(response.json()['verified']['ok'])

    def test_the_full_key_is_never_stored_returned_or_audited(self):
        with mock.patch.object(aiadmin, 'run_live_test', return_value=OK):
            first = self.put_key()
        everything = [first.text, self.client.get('/api/admin/ai').text, self.client.get('/api/admin/audit').text,
                      self.client.get('/api/admin/ai/usage?group=user').text]
        with catalog.connect() as db:
            ciphertext = db.execute('SELECT ciphertext FROM ai_keys').fetchone()[0]
            everything.append(json.dumps(db.execute('SELECT * FROM admin_audit').fetchall()))
        self.assertNotIn(ciphertext, KEY_A)
        self.assertNotIn(KEY_A, ciphertext)
        for text in everything:
            self.assertNotIn(KEY_A, text)
            self.assertNotIn('A' * 24, text)
        self.assertEqual(aiadmin.credentials()[0]['key'], KEY_A)

    def test_rotation_is_versioned_and_concurrent_changes_are_refused(self):
        with mock.patch.object(aiadmin, 'run_live_test', return_value=OK):
            self.assertEqual(self.put_key(version=0).status_code, 200)
            stale = self.put_key(key=KEY_B, version=0)
            self.assertEqual(stale.status_code, 409)
            self.assertIn('Another operator', stale.json()['detail'])
            self.assertEqual(aiadmin.credentials()[0]['key'], KEY_A)
            rotated = self.put_key(key=KEY_B, version=1)
        self.assertEqual(rotated.json()['keys']['primary']['version'], 2)
        self.assertEqual(aiadmin.credentials()[0]['key'], KEY_B)  # takes effect on the next request, no cache to clear
        with catalog.connect() as db:
            self.assertEqual(db.execute("SELECT version,status FROM ai_keys ORDER BY version").fetchall(), [(1, 'retired'), (2, 'active')])
        actions = [e['action'] for e in self.client.get('/api/admin/audit').json()]
        self.assertEqual(actions.count('key_activated'), 2)

    def test_revoke_requires_the_current_version(self):
        with mock.patch.object(aiadmin, 'run_live_test', return_value=OK):
            self.put_key()
        path = '/api/admin/ai/keys/primary/revoke'
        self.assertEqual(self.client.post(path, json={'password': 'nope nope nope', 'expected_version': 1}).status_code, 403)
        self.assertEqual(self.client.post(path, json={'password': PASSWORD, 'expected_version': 7}).status_code, 409)
        self.assertEqual(self.client.post(path, json={'password': PASSWORD, 'expected_version': 1}).status_code, 200)
        self.assertIsNone(self.client.get('/api/admin/ai').json()['keys']['primary'])
        self.assertEqual(aiadmin.credentials(), [])

    def test_repeated_wrong_passwords_lock_the_action(self):
        with mock.patch.object(aiadmin, 'run_live_test', return_value=OK):
            for _ in range(5):
                self.assertEqual(self.put_key(password='definitely wrong').status_code, 403)
            locked = self.put_key()
        self.assertEqual(locked.status_code, 429)

    def test_key_order_and_failover_only_on_rejected_keys(self):
        with mock.patch.object(aiadmin, 'run_live_test', return_value=OK):
            self.put_key('primary', KEY_A)
            self.put_key('fallback', KEY_B, 0)
        with mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'sk-ant-env-' + 'E' * 20}):
            self.assertEqual([c['source'] for c in aiadmin.credentials()], ['stored primary v1', 'environment', 'stored fallback v1'])
        seen = []

        class Provider:
            def __init__(self, model, api_key=None):
                self.api_key = api_key

            def complete(self, *args):
                seen.append(self.api_key)
                if self.api_key == KEY_A:
                    raise ai.AIUnavailable('rejected')
                return {'ok': True}, ai.Usage()

        with mock.patch.object(ai, 'AnthropicProvider', Provider):
            self.assertEqual(ai.get_provider().complete('s', 'u', {}, 10)[0], {'ok': True})
            self.assertEqual(seen, [KEY_A, KEY_B])
            seen.clear()

            class Limited(Provider):
                def complete(self, *args):
                    seen.append(self.api_key)
                    raise ai.AIError('rate limited')
            with mock.patch.object(ai, 'AnthropicProvider', Limited):
                with self.assertRaises(ai.AIError):
                    ai.get_provider().complete('s', 'u', {}, 10)
            self.assertEqual(seen, [KEY_A])  # an outage or rate limit never moves traffic to the other key
        self.assertIn('key_rejected', [e['action'] for e in self.client.get('/api/admin/audit').json()])

    def test_live_test_endpoint_reports_each_key(self):
        self.assertEqual(self.client.post('/api/admin/ai/test').status_code, 503)
        with mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'sk-ant-env-' + 'E' * 20}):
            with mock.patch.object(aiadmin, 'run_live_test', side_effect=[aiadmin.AdminError('Anthropic rejected this key.', 422)]):
                result = self.client.post('/api/admin/ai/test', json={}).json()
        self.assertEqual(result['results'], [{'source': 'environment', 'ok': False, 'error': 'Anthropic rejected this key.'}])
        self.assertEqual(self.client.post('/api/admin/ai/test', json={'model': 'gpt-4'}).status_code, 422)

    def test_live_test_records_cost_through_the_sdk(self):
        import anthropic
        response = mock.MagicMock()
        response.usage = mock.MagicMock(input_tokens=20, output_tokens=4)
        with mock.patch.object(anthropic, 'Anthropic') as client:
            client.return_value.messages.create.return_value = response
            result = aiadmin.run_live_test(1, KEY_A, 'claude-opus-5-5')
        self.assertEqual(client.call_args.kwargs['api_key'], KEY_A)
        self.assertEqual(client.return_value.messages.create.call_args.kwargs['max_tokens'], 16)
        self.assertTrue(result['ok'])
        rows = self.client.get('/api/admin/ai/usage?group=feature').json()['rows']
        self.assertEqual([(r['label'], r['requests'], r['cost_usd']) for r in rows], [('admin_test', 1, '0.000160')])
        for exc_name, status in (('AuthenticationError', 422), ('PermissionDeniedError', 422), ('NotFoundError', 422), ('RateLimitError', 429)):
            error = getattr(anthropic, exc_name)('x', response=mock.MagicMock(status_code=400, headers={}), body=None)
            with mock.patch.object(anthropic, 'Anthropic') as client:
                client.return_value.messages.create.side_effect = error
                with self.assertRaises(aiadmin.AdminError) as caught:
                    aiadmin.run_live_test(1, KEY_A, 'claude-opus-5-5')
            self.assertEqual(caught.exception.status, status)
            self.assertNotIn(KEY_A, caught.exception.message)


class UsageTests(AdminBase):
    def test_usage_is_grouped_by_model_feature_user_and_day(self):
        self.ledger('chat', 'claude-opus-5-5', '0.25', 100, user=1)
        self.ledger('chat_step', 'claude-opus-5-5', '0.75', 300, user=1)
        self.ledger('tender_analysis', 'claude-sonnet-5-5', '0.10', 50, user=2, day='2026-12-03')
        self.ledger('chat', 'claude-opus-5-5', '9', 50, day='2026-11-30')
        self.ledger('chat', 'claude-opus-5-5', '9', 50, status='failed')

        def rows(group, **extra):
            body = self.client.get('/api/admin/ai/usage', params={'group': group, **extra}).json()
            return {r['label']: (r['requests'], r['input_tokens'], r['cost_usd']) for r in body['rows']}
        self.assertEqual(rows('model'), {'claude-opus-5-5': (2, 400, '1.000000'), 'claude-sonnet-5-5': (1, 50, '0.100000')})
        self.assertEqual(rows('feature')['chat_step'], (1, 300, '0.750000'))
        self.assertEqual(rows('user'), {'admin@example.test': (2, 400, '1.000000'), 'user@example.test': (1, 50, '0.100000')})
        self.assertEqual(set(rows('day')), {'2026-12-10', '2026-12-03'})
        self.assertEqual(rows('model', month='2026-11'), {'claude-opus-5-5': (1, 50, '9.000000')})
        state = self.client.get('/api/admin/ai').json()
        self.assertEqual(state['spent_month_usd'], '1.10')
        self.assertEqual(self.client.get('/api/admin/ai/usage?group=password').status_code, 422)


if __name__ == '__main__':
    unittest.main()
