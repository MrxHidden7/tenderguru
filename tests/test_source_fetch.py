import json
import os
import tempfile
import unittest
from unittest import mock

from services.api import catalog, registry, source_fetch as fetch
from services.api import ai


SOURCE = {'id': 'example', 'name': 'Example authority', 'base_url': 'https://example.gov.in',
          'source_group': 'State departments'}
TABLE = '''<table><tr><th>Tender title</th><th>Publish date</th><th>Closing date</th><th>File</th></tr>
<tr><td>Tender for Bankura road repairs</td><td>10/12/2026</td><td>24/12/2026</td>
<td><a href="/files/notice.pdf">Download tender</a></td></tr></table>'''


class Client:
    def __init__(self, pages):
        self.pages = pages
        self.requested = []

    def get(self, url):
        self.requested.append(url)
        data = self.pages[url]
        if isinstance(data, Exception):
            raise data
        return data.encode(), url, 'text/html'

    raw = get


class CollectionTests(unittest.TestCase):
    def test_continuation_visits_new_pages_without_refreshing_old_pages(self):
        client = Client({'https://example.gov.in': '<a href="/page/2">Next</a>',
                         'https://example.gov.in/page/2': TABLE})
        first = fetch.collect(SOURCE, client=client, max_pages=1)
        self.assertEqual(first['pending'], 1)
        with catalog.connect() as db:
            db.execute("UPDATE collection_frontier SET checked_at='2020-01-01' WHERE url=?", ('https://example.gov.in',))
        second = fetch.collect(SOURCE, client=client, max_pages=1, unvisited_only=True)
        self.assertEqual(second['imported'], 1)
        self.assertEqual(client.requested, ['https://example.gov.in', 'https://example.gov.in/page/2'])

    def test_verification_on_later_page_is_not_hidden_as_partial_success(self):
        client = Client({'https://example.gov.in': TABLE + '<a href="/page/2">Next</a>',
                         'https://example.gov.in/page/2': fetch.AccessError('human_verification','CAPTCHA')})
        result = fetch.collect(SOURCE, client=client)
        self.assertEqual(result['state'], 'human_verification')
        self.assertEqual(result['pages'], 1)
        self.assertEqual(result['imported'], 1)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_DB': folder.name + '/test.sqlite3'}))
        catalog.initialize()

    def test_publishes_evidenced_dates_and_district_without_duplicates(self):
        client = Client({'https://example.gov.in': TABLE})
        first = fetch.collect(SOURCE, client=client)
        self.assertEqual(first['imported'], 1)
        with catalog.connect() as db:
            row = json.loads(db.execute("SELECT data FROM tenders WHERE id LIKE 'public-%'").fetchone()[0])
            self.assertEqual((row['district'], row['opens'], row['closes']), ('Bankura', '2026-12-10', '2026-12-24'))
            db.execute('UPDATE collection_frontier SET checked_at=NULL')
        fetch.collect(SOURCE, client=client)
        with catalog.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM tenders WHERE id LIKE 'public-%'").fetchone()[0], 1)

    def test_unknown_district_and_bad_dates_stay_in_intake(self):
        for page in [TABLE.replace('Bankura', 'India'), TABLE.replace('24/12/2026', '01/12/2026')]:
            source = SOURCE | {'id': str(len(page))}
            result = fetch.collect(source, client=Client({'https://example.gov.in': page}))
            self.assertEqual(result['imported'], 0)
            self.assertGreater(result['candidates'], 0)
        with catalog.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM tenders WHERE id LIKE 'public-%'").fetchone()[0], 0)

    def test_duplicate_document_retains_both_source_links(self):
        fetch.collect(SOURCE, client=Client({'https://example.gov.in': TABLE}))
        alias = SOURCE | {'id': 'alias', 'base_url': 'https://example.gov.in/tenders'}
        fetch.collect(alias, client=Client({'https://example.gov.in/tenders': TABLE}))
        with catalog.connect() as db:
            rows = db.execute("SELECT data FROM tenders WHERE id LIKE 'public-%'").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(set(json.loads(rows[0][0])['source_links']),
                         {'https://example.gov.in', 'https://example.gov.in/tenders'})

    def test_discovery_resumes_and_blocking_keeps_previous_records(self):
        first = TABLE + '<a href="/tenders/next">Next</a>'
        result = fetch.collect(SOURCE, max_pages=1, client=Client({'https://example.gov.in': first}))
        self.assertEqual(result['pending'], 1)
        result = fetch.collect(SOURCE, client=Client({'https://example.gov.in/tenders/next':
                                                     fetch.AccessError('human_verification', fetch.BLOCKED_MESSAGE)}))
        self.assertEqual(result['state'], 'human_verification')
        with catalog.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM tenders WHERE id LIKE 'public-%'").fetchone()[0], 1)

    def test_probe_does_not_import_or_discover(self):
        result = fetch.collect(SOURCE, probe=True, client=Client({'https://example.gov.in': TABLE}))
        self.assertEqual(result['state'], 'reachable')
        self.assertEqual(result['imported'], 0)
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM collection_intake').fetchone()[0], 0)

    def test_failed_pages_count_toward_the_pass_limit(self):
        with catalog.connect() as db:
            db.executemany('INSERT INTO collection_frontier(source_id,url,depth) VALUES (?,?,1)',
                           [('example', 'https://example.gov.in/tenders/' + str(i)) for i in range(10)])
        client = Client({'https://example.gov.in': TABLE,
                         'https://example.gov.in/tenders/0': OSError('unavailable'),
                         'https://example.gov.in/tenders/1': OSError('unavailable')})
        result = fetch.collect(SOURCE, max_pages=3, client=client)
        self.assertEqual(len(client.requested), 3)
        self.assertGreaterEqual(result['pending'], 8)

    def test_hijacked_or_gated_sources_are_never_fetched(self):
        client = Client({})
        for state in ('compromised_domain', 'authorised_feed_required'):
            source = dict(SOURCE, id=state, access_state=state, access_note='evidence')
            result = fetch.collect(source, client=client)
            self.assertEqual((result['state'], result['detail']), (state, 'evidence'))
        self.assertEqual(client.requested, [])

    def test_unresolved_and_supporting_sources_are_not_fetched_as_tenders(self):
        self.assertEqual(fetch.collect({'id': 'no-url'})['state'], 'unresolved')
        source = SOURCE | {'source_group': 'Supporting and discovery references'}
        self.assertEqual(fetch.collect(source)['state'], 'discovery_only')

    def test_unsafe_external_links_and_unrelated_documents_are_excluded(self):
        page = '''<a href="http://example.gov.in/tenders">Tenders</a>
        <a href="https://evil.example/tenders">Tenders</a>
        <a href="/tenders?page=2">Next</a>
        <li><a href="/privacy.pdf">Privacy policy</a></li>
        <li>Tender for Bankura roads <a href="/tender.zip">Download</a></li>'''
        pages, docs = fetch.links_and_documents(page, 'https://example.gov.in', SOURCE)
        self.assertEqual(pages, ['https://example.gov.in/tenders?page=2'])
        self.assertEqual([doc['url'] for doc in docs], ['https://example.gov.in/tender.zip'])
        self.assertFalse(fetch.allowed_url('https://example.gov.in:bad/tenders', {'example.gov.in'}))

    def test_sources_fail_independently(self):
        first = SOURCE | {'id': 'first'}
        second = SOURCE | {'id': 'second', 'base_url': 'https://other.gov.in'}
        with mock.patch.object(fetch, 'Client', side_effect=lambda seed: Client({seed: OSError('unavailable')})):
            result = fetch.run([first, second])
        self.assertEqual(len(result), 2)
        self.assertTrue(all(row['state'] == 'fetch_error' for row in result))


class NetworkPolicyTests(unittest.TestCase):
    def test_missing_robots_allows_public_listing_but_403_does_not(self):
        client = fetch.Client('https://example.gov.in')
        page = (b'<html>Tenders</html>', 'https://example.gov.in/tenders', 'text/html')
        with mock.patch.object(client, 'raw', side_effect=[fetch.AccessError('http_error', 'HTTP 404 from source'), page]) as raw:
            self.assertEqual(client.get('https://example.gov.in/tenders'), page)
            self.assertEqual(raw.call_count, 2)
        client.robots.clear()
        with mock.patch.object(client, 'raw', side_effect=fetch.AccessError('http_error', 'HTTP 403 from source')) as raw:
            with self.assertRaises(fetch.AccessError) as error:
                client.get('https://example.gov.in/tenders')
            self.assertEqual(error.exception.state, 'robots_unavailable')
            self.assertEqual(raw.call_count, 1)

    def test_robots_disallow_is_enforced(self):
        client = fetch.Client('https://example.gov.in')
        with mock.patch.object(client, 'raw', return_value=(b'User-agent: *\nDisallow: /tenders',
                                                           'https://example.gov.in/robots.txt', 'text/plain')):
            with self.assertRaises(fetch.AccessError) as error:
                client.get('https://example.gov.in/tenders')
        self.assertEqual(error.exception.state, 'robots_disallowed')

    def test_private_hosts_and_redirects_are_rejected(self):
        for host in ('127.0.0.1', '169.254.169.254', '::1', 'server.local', 'localhost'):
            with self.assertRaises(ValueError):
                fetch.public_host(host)
        client = fetch.Client('https://example.gov.in')
        with self.assertRaises(fetch.AccessError):
            client.validate('https://169.254.169.254/latest/meta-data')

    def test_combined_source_mapping_is_unchanged_by_collection(self):
        self.assertEqual(registry.validate_sources(), [])
        self.assertFalse(registry.source_coverage()['complete'])

    def test_pdf_analysis_accepts_registered_authorities_only(self):
        ai.check_document_url('https://wbsedcl.in/notices/tender.pdf')
        with self.assertRaises(ai.DocumentError):
            ai.check_document_url('https://unregistered.example/tender.pdf')
