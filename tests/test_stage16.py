"""Stage 16: teams, the private document vault, operator user/tender/source tools, and contractor merging."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from fastapi.testclient import TestClient

from services.api import district_sources
from services.api import contractors, manage, vault
from services.api.catalog import connect
from services.api.main import app

PASSWORD = 'a long enough passphrase'


def make_pdf(text):
    import pymupdf
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), text)
    data = document.tobytes()
    document.close()
    return data


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db', 'ANTHROPIC_API_KEY': ''}))
        self.client = self.enterContext(TestClient(app))
        self.tender_id = self.client.get('/api/tenders').json()[0]['id']

    def person(self, email):
        client = self.enterContext(TestClient(app))
        response = client.post('/api/session/signup', json={'email': email, 'password': PASSWORD})
        self.assertEqual(response.status_code, 200, response.text)
        with connect() as db:
            return client, db.execute('SELECT id FROM users WHERE email=?', (email,)).fetchone()[0]

    def make_operator(self, user_id):
        with connect() as db:
            db.execute('INSERT OR IGNORE INTO admins VALUES (?)', (user_id,))


class TeamTests(Base):
    def setUp(self):
        super().setUp()
        self.owner, self.owner_id = self.person('owner@example.test')
        self.editor, self.editor_id = self.person('editor@example.test')
        self.viewer, self.viewer_id = self.person('viewer@example.test')
        self.outsider, _ = self.person('outsider@example.test')
        self.team = self.owner.post('/api/teams', json={'name': 'Bridge bids'}).json()['id']
        for email, role in (('editor@example.test', 'editor'), ('viewer@example.test', 'viewer')):
            self.assertEqual(self.owner.post(f'/api/teams/{self.team}/members', json={'email': email, 'role': role}).status_code, 200)

    def test_members_see_the_team_and_outsiders_do_not(self):
        self.assertEqual([t['name'] for t in self.viewer.get('/api/teams').json()], ['Bridge bids'])
        self.assertEqual(self.outsider.get('/api/teams').json(), [])
        self.assertEqual(self.outsider.get(f'/api/teams/{self.team}/members').status_code, 404)
        self.assertEqual(self.outsider.get(f'/api/teams/{self.team}/tenders').status_code, 404)

    def test_inviting_never_reveals_whether_an_account_exists(self):
        known = self.owner.post(f'/api/teams/{self.team}/members', json={'email': 'outsider@example.test', 'role': 'viewer'}).json()
        unknown = self.owner.post(f'/api/teams/{self.team}/members', json={'email': 'nobody@example.test', 'role': 'viewer'}).json()
        self.assertEqual(known, unknown)

    def test_roles_gate_what_people_can_do(self):
        url = f'/api/teams/{self.team}/tenders'
        self.assertEqual(self.viewer.put(url, json={'tender_id': self.tender_id}).status_code, 403)
        self.assertEqual(self.editor.put(url, json={'tender_id': self.tender_id, 'note': 'Check EMD'}).status_code, 200)
        shared = self.viewer.get(url).json()
        self.assertEqual((shared[0]['tender']['id'], shared[0]['note'], shared[0]['added_by']), (self.tender_id, 'Check EMD', 'editor@example.test'))
        self.assertEqual(self.viewer.delete(f'{url}/{self.tender_id}').status_code, 403)
        self.assertEqual(self.editor.post(f'/api/teams/{self.team}/members', json={'email': 'x@example.test', 'role': 'viewer'}).status_code, 403)
        self.assertEqual(self.editor.delete(f'/api/teams/{self.team}').status_code, 403)
        self.assertEqual(self.editor.delete(f'{url}/{self.tender_id}').status_code, 200)
        self.assertEqual(self.viewer.get(url).json(), [])

    def test_unknown_tender_is_rejected(self):
        self.assertEqual(self.owner.put(f'/api/teams/{self.team}/tenders', json={'tender_id': 'nope'}).status_code, 404)

    def test_the_last_owner_cannot_be_demoted_or_leave(self):
        self.assertEqual(self.owner.put(f'/api/teams/{self.team}/members/{self.owner_id}', json={'role': 'viewer'}).status_code, 409)
        self.assertEqual(self.owner.delete(f'/api/teams/{self.team}/members/{self.owner_id}').status_code, 409)
        self.assertEqual(self.owner.put(f'/api/teams/{self.team}/members/{self.editor_id}', json={'role': 'owner'}).status_code, 200)
        self.assertEqual(self.owner.delete(f'/api/teams/{self.team}/members/{self.owner_id}').status_code, 200)
        self.assertEqual(self.owner.get('/api/teams').json(), [])

    def test_a_member_can_leave_but_not_remove_others(self):
        self.assertEqual(self.viewer.delete(f'/api/teams/{self.team}/members/{self.editor_id}').status_code, 403)
        self.assertEqual(self.viewer.delete(f'/api/teams/{self.team}/members/{self.viewer_id}').status_code, 200)
        self.assertEqual(self.viewer.get('/api/teams').json(), [])

    def test_deleting_a_team_removes_its_shortlist(self):
        self.owner.put(f'/api/teams/{self.team}/tenders', json={'tender_id': self.tender_id})
        self.assertEqual(self.owner.delete(f'/api/teams/{self.team}').status_code, 200)
        with connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM team_tenders').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM team_members').fetchone()[0], 0)

    def test_signed_out_callers_get_401(self):
        anonymous = self.enterContext(TestClient(app))
        for method, path in (('get', '/api/teams'), ('post', '/api/teams'), ('get', f'/api/teams/{self.team}/tenders')):
            self.assertEqual(getattr(anonymous, method)(path).status_code if method == 'get' else anonymous.post(path, json={'name': 'xx'}).status_code, 401, path)

    def test_team_limits(self):
        for number in range(9):
            self.assertEqual(self.owner.post('/api/teams', json={'name': f'Team {number}'}).status_code, 200)
        self.assertEqual(self.owner.post('/api/teams', json={'name': 'One too many'}).status_code, 409)


class VaultTests(Base):
    def setUp(self):
        super().setUp()
        self.me, self.me_id = self.person('me@example.test')
        self.other, _ = self.person('other@example.test')

    def upload(self, client, name, data, tender=''):
        query = {'name': name} | ({'tender_id': tender} if tender else {})
        return client.put('/api/vault', params=query, content=data, headers={'Content-Type': 'application/octet-stream'})

    def test_a_pdf_is_stored_listed_searched_and_downloaded(self):
        pdf = make_pdf('Earnest money deposit shall be two percent of the estimate.')
        stored = self.upload(self.me, 'Bid draft.pdf', pdf, self.tender_id)
        self.assertEqual(stored.status_code, 200, stored.text)
        doc = stored.json()
        self.assertEqual((doc['mime'], doc['pages'], doc['tender_id']), ('application/pdf', 1, self.tender_id))
        self.assertEqual([d['name'] for d in self.me.get(f'/api/vault?tender_id={self.tender_id}').json()], ['Bid draft.pdf'])
        hits = self.me.get('/api/vault/search', params={'q': 'earnest money'}).json()
        self.assertEqual((hits[0]['id'], hits[0]['hits'][0]['page']), (doc['id'], 1))
        self.assertIn('Earnest money', hits[0]['hits'][0]['snippet'])
        self.assertEqual(self.me.get('/api/vault/search', params={'q': 'earnest xyzzy'}).json(), [])
        file = self.me.get(f"/api/vault/{doc['id']}/file")
        self.assertEqual(file.content, pdf)
        self.assertIn('attachment', file.headers['content-disposition'])
        self.assertEqual(file.headers['x-content-type-options'], 'nosniff')

    def test_one_users_files_are_invisible_to_everyone_else(self):
        doc = self.upload(self.me, 'secret.txt', b'rate card: confidential figure 4821').json()
        self.assertEqual(self.other.get('/api/vault').json(), [])
        self.assertEqual(self.other.get(f"/api/vault/{doc['id']}/file").status_code, 404)
        self.assertEqual(self.other.delete(f"/api/vault/{doc['id']}").status_code, 404)
        self.assertEqual(self.other.get('/api/vault/search', params={'q': '4821'}).json(), [])
        self.assertEqual(len(self.me.get('/api/vault/search', params={'q': '4821'}).json()), 1)

    def test_only_documents_with_readable_text_are_accepted(self):
        self.assertEqual(self.upload(self.me, 'a.exe', b'MZ\x90\x00binary').status_code, 415)
        self.assertEqual(self.upload(self.me, 'a.txt', b'\x00\x01binary').status_code, 415)
        self.assertEqual(self.upload(self.me, 'fake.pdf', b'not really a pdf').status_code, 415)
        self.assertEqual(self.upload(self.me, 'empty.txt', b'').status_code, 422)
        import pymupdf
        blank = pymupdf.open()
        blank.new_page()
        scanned = blank.tobytes()
        self.assertEqual(self.upload(self.me, 'scan.pdf', scanned).status_code, 422)

    def test_size_duplicates_and_quota(self):
        with mock.patch.object(vault, 'MAX_BYTES', 50):
            self.assertEqual(self.upload(self.me, 'big.txt', b'x' * 51).status_code, 413)
        self.assertEqual(self.upload(self.me, 'a.txt', b'same').status_code, 200)
        self.assertEqual(self.upload(self.me, 'b.txt', b'same').status_code, 409)
        with mock.patch.object(vault, 'MAX_DOCS', 1):
            self.assertEqual(self.upload(self.me, 'c.txt', b'other').status_code, 409)
        self.assertEqual(self.upload(self.me, 'd.txt', b'x', 'no-such-tender').status_code, 404)

    def test_file_names_cannot_escape_or_inject(self):
        doc = self.upload(self.me, '..\\..\\etc/pass"wd<script>.txt', b'hello').json()
        self.assertNotIn('/', doc['name'])
        self.assertNotIn('\\', doc['name'])
        self.assertNotIn('"', doc['name'])
        self.assertNotIn('<', doc['name'])

    def test_signed_out_callers_get_401(self):
        anonymous = self.enterContext(TestClient(app))
        for path in ('/api/vault', '/api/vault/search?q=a', '/api/vault/1/file'):
            self.assertEqual(anonymous.get(path).status_code, 401, path)
        self.assertEqual(anonymous.put('/api/vault?name=a.txt', content=b'x').status_code, 401)


class OperatorToolTests(Base):
    def setUp(self):
        super().setUp()
        self.boss, self.boss_id = self.person('boss@example.test')
        self.make_operator(self.boss_id)
        self.member, self.member_id = self.person('member@example.test')

    def test_collection_evidence_is_operator_only_and_intake_is_paginated(self):
        from services.api import source_fetch
        source_fetch.save_status('example', source_fetch.stamp(), 'http_error', 'HTTP 503', 0, 0, 0)
        with connect() as db:
            db.executemany('INSERT INTO collection_intake VALUES (?,?,?,?,?,?,?,?,?)',
                           [(str(i), 'example', 'https://example.gov.in/tender.pdf', 'https://example.gov.in',
                             'Tender notice', 'Evidence', source_fetch.stamp(), source_fetch.stamp(), 'extraction_required')
                            for i in range(3)])
        for path in ('/api/admin/source-collection', '/api/admin/source-intake'):
            self.assertEqual(self.member.get(path).status_code, 403)
        results = self.boss.get('/api/admin/source-collection').json()
        self.assertEqual(results['sources'][0]['state'], 'http_error')
        self.assertEqual(results['intake']['extraction_required'], 3)
        first = self.boss.get('/api/admin/source-intake?limit=2').json()
        self.assertEqual((len(first['records']), first['total'], first['next_offset']), (2, 3, 2))
        second = self.boss.get('/api/admin/source-intake?limit=2&offset=2').json()
        self.assertEqual((len(second['records']), second['next_offset']), (1, None))

    def test_user_overview_and_operator_changes(self):
        users = {u['email']: u for u in self.boss.get('/api/admin/users').json()}
        self.assertTrue(users['boss@example.test']['operator'])
        self.assertFalse(users['member@example.test']['operator'])
        self.assertNotIn('password', json.dumps(users))
        self.assertEqual(self.boss.put(f'/api/admin/users/{self.member_id}/operator', json={'operator': True}).json(), {'operator': True})
        self.assertEqual(self.member.get('/api/admin/users').status_code, 200)
        self.assertEqual(self.boss.put(f'/api/admin/users/{self.boss_id}/operator', json={'operator': False}).status_code, 409)
        self.assertEqual(self.boss.put(f'/api/admin/users/{self.member_id}/operator', json={'operator': False}).json(), {'operator': False})
        self.assertEqual(self.member.get('/api/admin/users').status_code, 403)

    def test_the_last_operator_cannot_be_removed(self):
        with connect() as db:
            with self.assertRaises(manage.ManageError):
                manage.set_operator(db, 999, self.boss_id, False)

    def test_sign_out_everywhere_ends_the_sessions(self):
        self.assertEqual(self.member.get('/api/session').json()['email'], 'member@example.test')
        self.assertGreaterEqual(self.boss.post(f'/api/admin/users/{self.member_id}/sign-out').json()['signed_out'], 1)
        self.assertIsNone(self.member.get('/api/session').json()['email'])

    def test_a_hidden_tender_leaves_listings_and_analytics_and_can_return(self):
        before = self.client.get('/api/tenders').json()
        target = before[0]['id']
        self.assertEqual(self.boss.put(f'/api/admin/tenders/{target}/hidden', json={'reason': 'Duplicate of another notice'}).json(), {'hidden': True})
        self.assertNotIn(target, [t['id'] for t in self.client.get('/api/tenders').json()])
        self.assertEqual(self.client.get(f'/api/tenders/{target}').status_code, 404)
        self.assertEqual(self.client.get('/api/analytics').json()['totals']['tenders'], len(before) - 1)
        self.assertEqual(self.boss.get('/api/admin/hidden-tenders').json()[0]['id'], target)
        self.assertEqual(self.boss.put(f'/api/admin/tenders/{target}/hidden', json={'reason': 'x'}).status_code, 422)
        self.assertEqual(self.boss.delete(f'/api/admin/tenders/{target}/hidden').json(), {'hidden': False})
        self.assertIn(target, [t['id'] for t in self.client.get('/api/tenders').json()])
        self.assertEqual(self.boss.delete(f'/api/admin/tenders/{target}/hidden').status_code, 404)
        actions = [a['action'] for a in self.boss.get('/api/admin/audit').json()]
        self.assertIn('tender_hidden', actions)
        self.assertIn('tender_unhidden', actions)

    def test_source_job_health_states(self):
        now = datetime.now(timezone.utc)
        with connect() as db:
            for district, runs in {
                'Bankura': [(now - timedelta(hours=2), 5, None)],
                'Birbhum': [(now - timedelta(hours=40), 5, None)],
                'Hooghly': [(now - timedelta(hours=1), 0, 'timeout'), (now - timedelta(hours=7), 0, 'timeout'), (now - timedelta(hours=13), 0, 'timeout')],
            }.items():
                for stamp, records, error in reversed(runs):
                    db.execute('INSERT INTO source_runs(district,checked_at,records,error) VALUES (?,?,?,?)', (district, stamp.isoformat(), records, error))
            states = {j['district']: j for j in manage.source_jobs(db, ['Bankura', 'Birbhum', 'Hooghly', 'Malda'], now)}
        self.assertEqual([states[d]['state'] for d in ('Bankura', 'Birbhum', 'Hooghly', 'Malda')], ['ok', 'stale', 'failing', 'never run'])
        self.assertEqual(states['Hooghly']['failing_in_a_row'], 3)
        self.assertEqual(states['Hooghly']['last_error'], 'timeout')
        payload = self.boss.get('/api/admin/source-jobs').json()
        self.assertEqual(len(payload['districts']), len(district_sources.SOURCES))  # 21 of 23 districts have a connector
        self.assertFalse(payload['running'])

    def test_running_a_source_is_one_at_a_time_and_validated(self):
        self.assertEqual(self.boss.post('/api/admin/source-jobs/Atlantis/run').status_code, 404)
        import services.api.main as main
        calls = []
        with mock.patch.object(main, 'sync_district', lambda district: calls.append(district)):
            self.assertEqual(self.boss.post('/api/admin/source-jobs/Bankura/run').status_code, 202)
            for _ in range(50):
                if not main._sync_lock.locked():
                    break
                import time
                time.sleep(0.02)
        self.assertEqual(calls, ['Bankura'])
        self.assertTrue(main._sync_lock.acquire(blocking=False))
        try:
            self.assertEqual(self.boss.post('/api/admin/source-jobs/Bankura/run').status_code, 409)
        finally:
            main._sync_lock.release()
        self.assertEqual(self.member.post('/api/admin/source-jobs/Bankura/run').status_code, 403)


class VersionAndDuplicateTests(Base):
    def setUp(self):
        super().setUp()
        self.boss, boss_id = self.person('boss@example.test')
        self.make_operator(boss_id)

    def stored(self, tender_id):
        with connect() as db:
            return json.loads(db.execute('SELECT data FROM tenders WHERE id=?', (tender_id,)).fetchone()[0])

    def test_a_changed_notice_keeps_its_earlier_text_and_an_unchanged_one_does_not(self):
        from services.api.import_bankura import store_rows
        row = self.stored(self.tender_id)
        with connect() as db:
            store_rows(db, [dict(row, checked='2026-12-10')])  # only the check date moved
        self.assertEqual(self.boss.get(f'/api/admin/tenders/{self.tender_id}/versions').json(), [])
        with connect() as db:
            store_rows(db, [dict(row, checked='2026-12-11', closes='2027-01-31', title='Corrected title')])
        versions = self.boss.get(f'/api/admin/tenders/{self.tender_id}/versions').json()
        self.assertEqual(len(versions), 1)
        self.assertEqual(versions[0]['changes']['closes'], {'was': row['closes'], 'now': '2027-01-31'})
        self.assertEqual(versions[0]['changes']['title']['was'], row['title'])
        self.assertNotIn('checked', versions[0]['changes'])
        self.assertEqual(self.boss.get('/api/admin/tenders/nope/versions').status_code, 404)

    def test_at_most_twenty_versions_are_kept(self):
        from services.api.import_bankura import store_rows
        row = self.stored(self.tender_id)
        for number in range(25):
            with connect() as db:
                store_rows(db, [dict(row, checked=f'2026-12-{10 + number // 2:02d}' if False else '2027-01-01', title=f'Title {number}')])
        self.assertEqual(len(self.boss.get(f'/api/admin/tenders/{self.tender_id}/versions').json()), 20)

    def test_duplicates_are_reported_for_review_not_hidden(self):
        row = self.stored(self.tender_id)
        copy = dict(row, id=row['id'] + '-copy')
        with connect() as db:
            db.execute('INSERT INTO tenders VALUES (?,?)', (copy['id'], json.dumps(copy)))
        groups = self.boss.get('/api/admin/tender-duplicates').json()
        self.assertTrue(any({t['id'] for t in g['tenders']} == {row['id'], copy['id']} for g in groups))
        self.assertIn(copy['id'], [t['id'] for t in self.client.get('/api/tenders').json()])  # still visible until an operator decides
        self.boss.put(f"/api/admin/tenders/{copy['id']}/hidden", json={'reason': 'Duplicate listing'})
        groups = self.boss.get('/api/admin/tender-duplicates').json()
        self.assertFalse(any(copy['id'] in {t['id'] for t in g['tenders']} for g in groups))


class MergeTests(Base):
    AWARDS = [
        dict(id='a1', contractor='Roy Construction Pvt Ltd', department='PWD', district='Bankura', category='Roads', amount='100', currency='INR', awarded='2026-01-02'),
        dict(id='a2', contractor='Roy Constructions Pvt Ltd', department='PWD', district='Bankura', category='Roads', amount='50', currency='INR', awarded='2026-02-02'),
        dict(id='a3', contractor='Other Builders', department='PWD', district='Bankura', category='Roads', amount='10', currency='INR', awarded='2026-03-02'),
    ]

    def setUp(self):
        super().setUp()
        self.boss, boss_id = self.person('boss@example.test')
        self.make_operator(boss_id)
        with connect() as db:
            db.execute('DELETE FROM awards')
            for award in self.AWARDS:
                db.execute('INSERT INTO awards VALUES (?,?)', (award['id'], json.dumps(award)))
        self.a, self.b = contractors.contractor_id('Roy Construction Pvt Ltd'), contractors.contractor_id('Roy Constructions Pvt Ltd')

    def test_similar_names_stay_separate_until_an_operator_merges_them(self):
        self.assertEqual(len(contractors.build_profiles()), 3)
        self.assertEqual(self.boss.get('/api/admin/contractor-duplicates').json()[0]['similarity'] > 0.88, True)
        result = self.boss.post('/api/admin/contractor-merges', json={'alias': self.b, 'target': self.a})
        self.assertEqual(result.json(), {'merged': self.b, 'into': self.a})
        profiles = contractors.build_profiles()
        self.assertEqual(len(profiles), 2)
        merged = profiles[self.a]
        self.assertEqual(merged['award_count'], 2)
        self.assertEqual(merged['values']['INR']['total'], '150')
        self.assertEqual(len(merged['aliases']), 1)
        self.assertEqual(self.client.get(f'/api/contractors/{self.b}').json()['id'], self.a)  # the old link still works

    def test_merges_are_validated_reversible_and_audited(self):
        self.assertEqual(self.boss.post('/api/admin/contractor-merges', json={'alias': self.a, 'target': self.a}).status_code, 422)
        self.assertEqual(self.boss.post('/api/admin/contractor-merges', json={'alias': 'c-ghost', 'target': self.a}).status_code, 422)
        self.boss.post('/api/admin/contractor-merges', json={'alias': self.b, 'target': self.a})
        self.assertEqual(self.boss.post('/api/admin/contractor-merges', json={'alias': self.a, 'target': self.b}).status_code, 422)  # would loop
        self.assertEqual(len(self.boss.get('/api/admin/contractor-merges').json()), 1)
        self.assertEqual(self.boss.delete(f'/api/admin/contractor-merges/{self.b}').json(), {'unmerged': self.b})
        self.assertEqual(len(contractors.build_profiles()), 3)
        self.assertEqual(self.boss.delete(f'/api/admin/contractor-merges/{self.b}').status_code, 404)
        actions = [a['action'] for a in self.boss.get('/api/admin/audit').json()]
        self.assertIn('contractors_merged', actions)
        self.assertIn('contractors_unmerged', actions)

    def test_only_operators_can_merge(self):
        member, _ = self.person('member@example.test')
        self.assertEqual(member.post('/api/admin/contractor-merges', json={'alias': self.b, 'target': self.a}).status_code, 403)


if __name__ == '__main__':
    unittest.main()
