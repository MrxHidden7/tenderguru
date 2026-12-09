"""Security regression tests: who may call what, what leaks, and what a hostile string can do.

These do not prove the site is secure; they pin down the properties already relied on so a later change cannot quietly
remove one (an admin route without the operator check, a missing header, an unescaped title).
"""
import json
import os
import re
import tempfile
import unittest
from unittest import mock

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from services.api.catalog import connect
from services.api.main import app

PASSWORD = 'a long enough passphrase'
SQL_STRINGS = ["' OR '1'='1", "'; DROP TABLE tenders; --", '" OR 1=1 --', "%' UNION SELECT data FROM tenders --", '\x00', 'a' * 5000]


def routes(prefix):
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith(prefix):
            for method in route.methods - {'HEAD', 'OPTIONS'}:
                yield method, re.sub(r'\{[^}]+\}', 'x', route.path)


class SecurityCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db',
                                                       'ANTHROPIC_API_KEY': '', 'TENDERGURU_SECURE_COOKIE': ''}))
        self.client = self.enterContext(TestClient(app))

    def sign_up(self, client=None, email='someone@example.test'):
        client = client or self.client
        response = client.post('/api/session/signup', json={'email': email, 'password': PASSWORD})
        self.assertEqual(response.status_code, 200, response.text)
        return response


class AccessTests(SecurityCase):
    def test_there_are_admin_routes_to_check(self):
        self.assertGreater(len(list(routes('/api/admin'))), 20)

    def test_every_admin_route_refuses_an_anonymous_caller(self):
        for method, path in routes('/api/admin'):
            response = self.client.request(method, path, json={})
            # 401 (not signed in) or 422 (body rejected before the handler ran); never data, never success, never a crash
            self.assertIn(response.status_code, (401, 422), f'{method} {path} -> {response.status_code}')

    def test_every_admin_get_is_exactly_401_without_a_session(self):
        for method, path in routes('/api/admin'):
            if method == 'GET':
                self.assertEqual(self.client.get(path).status_code, 401, path)

    def test_a_signed_in_non_operator_is_refused_everywhere_under_admin(self):
        self.sign_up()
        for method, path in routes('/api/admin'):
            response = self.client.request(method, path, json={})
            self.assertIn(response.status_code, (403, 422), f'{method} {path} -> {response.status_code}')
            if method == 'GET':
                self.assertEqual(response.status_code, 403, path)

    def test_private_endpoints_need_a_session(self):
        for path in ('/api/workspace', '/api/pipeline', '/api/notifications', '/api/company-credentials',
                     '/api/saved-contractors', '/api/tenders?saved=true', '/api/teams', '/api/vault', '/api/vault/search?q=a'):
            self.assertEqual(self.client.get(path).status_code, 401, path)

    def test_one_users_data_is_not_visible_to_another(self):
        first = self.client
        self.sign_up(first, 'first@example.test')
        tender = first.get('/api/tenders').json()[0]['id']
        self.assertEqual(first.put(f'/api/saved/{tender}').status_code, 200)
        self.assertEqual([row['id'] for row in first.get('/api/tenders?saved=true').json()], [tender])
        with TestClient(app) as second:
            self.sign_up(second, 'second@example.test')
            self.assertEqual(second.get('/api/tenders?saved=true').json(), [])


class RequestTests(SecurityCase):
    def test_cross_origin_writes_are_refused(self):
        response = self.client.post('/api/session/login', json={'email': 'a@example.test', 'password': PASSWORD},
                                    headers={'Origin': 'https://evil.example'})
        self.assertEqual(response.status_code, 403)

    def test_sql_metacharacters_in_filters_are_just_text(self):
        before = len(self.client.get('/api/tenders').json())
        for text in SQL_STRINGS:
            for field in ('q', 'district', 'department', 'category'):
                response = self.client.get('/api/tenders', params={field: text})
                self.assertEqual(response.status_code, 200, (field, text[:20]))
                self.assertIsInstance(response.json(), list)
        self.assertEqual(len(self.client.get('/api/tenders').json()), before)
        self.assertEqual(len(self.client.get('/api/awards', params={'q': SQL_STRINGS[1]}).json()), len(self.client.get('/api/awards', params={'q': 'zzzz'}).json()))

    def test_static_files_cannot_escape_the_web_folder(self):
        for path in ('/assets/..%2f..%2fservices%2fapi%2fmain.py', '/assets/%2e%2e/services/api/main.py',
                     '/assets/....//services/api/main.py'):
            response = self.client.get(path)
            self.assertNotIn('FastAPI(', response.text, path)
            self.assertNotEqual(response.status_code, 500, path)

    def test_errors_are_short_json_without_internals(self):
        for response in (self.client.get('/api/tenders/does-not-exist'), self.client.get('/api/tenders?status=Nope'),
                         self.client.post('/api/session/login', content=b'not json', headers={'Content-Type': 'application/json'})):
            self.assertIn(response.status_code, (404, 422))
            for marker in ('Traceback', 'File "', 'sqlite3', 'services/api'):
                self.assertNotIn(marker, response.text)

    def test_login_does_not_reveal_which_emails_exist(self):
        self.sign_up(email='real@example.test')
        with TestClient(app) as stranger:
            wrong = stranger.post('/api/session/login', json={'email': 'real@example.test', 'password': 'not the right passphrase'})
            unknown = stranger.post('/api/session/login', json={'email': 'nobody@example.test', 'password': 'not the right passphrase'})
        self.assertEqual((wrong.status_code, wrong.json()), (unknown.status_code, unknown.json()))
        self.assertEqual(wrong.status_code, 401)

    def test_logout_ends_the_session_on_the_server(self):
        self.sign_up()
        token = self.client.cookies.get('tg_session')
        self.assertEqual(self.client.get('/api/workspace').status_code, 200)
        self.client.delete('/api/session')
        with TestClient(app) as replay:
            replay.cookies.set('tg_session', token)
            self.assertEqual(replay.get('/api/workspace').status_code, 401)

    def test_no_secret_or_hash_ever_comes_back_from_the_session_or_workspace(self):
        self.sign_up()
        for path in ('/api/session', '/api/workspace', '/api/notifications'):
            body = self.client.get(path).text
            self.assertNotIn('pbkdf2', body.lower())
            self.assertNotIn('"password"', body.lower())
            self.assertNotIn(PASSWORD, body)


class CookieAndHeaderTests(SecurityCase):
    def test_session_cookie_is_http_only_and_same_site(self):
        header = self.sign_up().headers['set-cookie'].lower()
        self.assertIn('httponly', header)
        self.assertIn('samesite=lax', header)
        self.assertNotIn('secure', header.replace('samesite', ''))

    def test_cookie_is_secure_when_the_site_runs_over_https(self):
        with mock.patch.dict(os.environ, {'TENDERGURU_SECURE_COOKIE': '1'}):
            header = self.sign_up(email='secure@example.test').headers['set-cookie'].lower()
        self.assertIn('secure', header.replace('samesite', ''))

    def test_every_kind_of_response_carries_the_security_headers(self):
        for response in (self.client.get('/'), self.client.get('/analytics'), self.client.get('/api/health'),
                         self.client.get('/api/tenders/nope'), self.client.get('/api/tenders?status=Nope'),
                         self.client.get('/assets/app.js'), self.client.get('/no/such/page')):
            headers = response.headers
            self.assertEqual(headers.get('x-content-type-options'), 'nosniff', response.url)
            self.assertIn("frame-ancestors 'none'", headers.get('content-security-policy', ''), response.url)
            self.assertIn("default-src 'self'", headers.get('content-security-policy', ''), response.url)
            self.assertIn('geolocation=()', headers.get('permissions-policy', ''), response.url)
            self.assertTrue(headers.get('referrer-policy'), response.url)

    def test_hsts_only_over_https(self):
        self.assertNotIn('strict-transport-security', self.client.get('/api/health').headers)
        secure = self.client.get('/api/health', headers={'X-Forwarded-Proto': 'https'})
        self.assertIn('max-age=', secure.headers['strict-transport-security'])

    def test_csp_forbids_inline_script_and_third_party_sources(self):
        policy = self.client.get('/').headers['content-security-policy']
        self.assertNotIn('unsafe-inline', policy)
        self.assertNotIn('unsafe-eval', policy)
        self.assertNotIn('http', policy)
        self.assertNotIn('*', policy)

    def test_pages_do_not_ship_inline_scripts_or_handlers(self):
        for path in ('/', '/analytics', '/awards', '/workspace'):
            html = self.client.get(path).text
            self.assertNotRegex(html, r'<script(?![^>]*\bsrc=)[^>]*>\s*\S', path)
            self.assertNotRegex(html, r'\son[a-z]+\s*=\s*["\']', path)


class EscapingTests(SecurityCase):
    def test_a_hostile_title_is_escaped_on_the_server_rendered_page(self):
        first = self.client.get('/api/tenders').json()[0]
        with connect() as db:
            data = json.loads(db.execute('SELECT data FROM tenders WHERE id=?', (first['id'],)).fetchone()[0])
            data['title'] = '<script>alert(1)</script><img src=x onerror=alert(2)>'
            db.execute('UPDATE tenders SET data=? WHERE id=?', (json.dumps(data), first['id']))
        page = self.client.get('/tenders/' + first['id']).text
        self.assertNotIn('<script>alert(1)', page)
        self.assertNotIn('<img src=x', page)

    def test_a_hostile_title_cannot_run_as_a_spreadsheet_formula(self):
        first = self.client.get('/api/tenders').json()[0]
        with connect() as db:
            data = json.loads(db.execute('SELECT data FROM tenders WHERE id=?', (first['id'],)).fetchone()[0])
            data['title'] = '=HYPERLINK("http://evil.example","click")'
            db.execute('UPDATE tenders SET data=? WHERE id=?', (json.dumps(data), first['id']))
        text = self.client.get('/api/tenders.csv', params={'q': 'HYPERLINK'}).content.decode('utf-8-sig')
        self.assertIn("'=HYPERLINK", text)
        self.assertNotRegex(text, r'(^|,)"?=HYPERLINK')


if __name__ == '__main__':
    unittest.main()
