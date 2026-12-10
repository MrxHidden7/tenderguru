import os
import tempfile
import unittest
from datetime import date
from unittest import mock
from urllib.parse import urlsplit

from services.api import catalog, district_sources, registry

ROW = ('<tr><td>{title}</td><td>Ref {n}</td><td>09/12/2026</td><td>16/12/2026</td>'
       '<td><a href="https://cdn.s3waas.gov.in/s3abc/uploads/2026/12/{doc}.pdf">PDF</a></td></tr>')
HEAD = '<table><tr><th>Title</th><th>Description</th><th>Start Date</th><th>End Date</th><th>File</th></tr>'


def page(*rows, next_link=None):
    body = HEAD + ''.join(ROW.format(title='Notice ' + str(n), n=n, doc='20261209%07d' % n) for n in rows) + '</table>'
    if next_link:
        body += '<a rel="next" href="%s">Next</a>' % next_link
    return ('<html><body>' + body + '</body></html>').encode()


class FakeResponse:
    def __init__(self, content):
        self.content = content
        self.headers = mock.Mock(get_content_type=lambda: 'text/html')

    def read(self, limit=None):
        return self.content

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class RegistryTests(unittest.TestCase):
    def test_every_synchronised_district_is_a_known_valid_source(self):
        self.assertGreaterEqual(len(district_sources.SOURCES), 18)
        for district, url in district_sources.SOURCES.items():
            self.assertEqual(registry.resolve_district(district), district, district)
            parts = urlsplit(url)
            self.assertEqual(parts.scheme, 'https', district)
            self.assertTrue(parts.netloc.endswith(('.gov.in', '.nic.in')), district)  # government-only domains
            self.assertTrue(parts.path.startswith('/notice_category/'), district)
        domains = [urlsplit(url).netloc for url in district_sources.SOURCES.values()]
        self.assertEqual(len(domains), len(set(domains)), 'two districts share one source')

    def test_registry_rows_do_not_overclaim(self):
        self.assertEqual(registry.validate_sources(), [])
        for row in registry.SOURCES:
            if row.get('district'):
                self.assertEqual(row['connector_status'], 'connector_available')  # not "integrated" before repeated live runs
                self.assertIn('live site', row['validation'])
            if row['connector_status'] == 'not_integrated':
                self.assertFalse(row.get('district'), row['id'] + ' is not collected, so it must not name a synced district')
        for blocked in ('wb-eprocurement', 'cppp', 'gem-bidplus'):
            self.assertEqual(next(r for r in registry.SOURCES if r['id'] == blocked)['connector_status'], 'not_integrated')


class SyncTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db'}))
        for target in ('services.api.catalog.today', 'services.api.district_sources.today'):
            self.enterContext(mock.patch(target, return_value=date(2026, 12, 10)))
        self.enterContext(mock.patch('services.api.district_sources.time.sleep'))
        catalog.initialize()

    def run_sync(self, pages, district='Birbhum'):
        base = district_sources.SOURCES[district]
        served = {base + key: content for key, content in pages.items()}
        requested = []

        class Opener:
            def open(self, request, timeout=None):
                requested.append(request.full_url)
                return FakeResponse(served[request.full_url])
        with mock.patch.object(district_sources, 'build_opener', return_value=Opener()):
            return district_sources.sync(district), requested

    def tender_count(self):
        with catalog.connect() as db:
            return db.execute('SELECT COUNT(*) FROM tenders').fetchone()[0]

    def last_run(self):
        with catalog.connect() as db:
            return db.execute('SELECT district,records,error FROM source_runs ORDER BY id DESC').fetchone()

    def test_an_empty_page_after_the_first_ends_the_listing_cleanly(self):
        result, requested = self.run_sync({'': page(1, 2, next_link='page/2/'), 'page/2/': b'<html><body>No more</body></html>'})
        self.assertEqual(result, {'district': 'Birbhum', 'records': 2, 'error': None})
        self.assertEqual(len(requested), 2)
        self.assertEqual(self.last_run(), ('Birbhum', 2, None))

    def test_all_pages_are_collected(self):
        before = self.tender_count()
        result, _ = self.run_sync({'': page(1, 2, next_link='page/2/'), 'page/2/': page(3, next_link='/notice_category/tenders/page/3/'),
                                   'page/3/': page(4)})
        self.assertEqual((result['records'], result['error']), (4, None))
        self.assertEqual(self.tender_count() - before, 4)

    def test_an_empty_first_page_is_reported_as_a_changed_layout(self):
        result, _ = self.run_sync({'': b'<html><body><p>Redesigned</p></body></html>'})
        self.assertEqual(result['records'], 0)
        self.assertIn('No tender rows', result['error'])
        self.assertEqual(self.last_run()[2], result['error'])

    def test_a_site_that_says_it_has_no_notices_is_not_a_failure(self):
        empty = b'<html><body><h1>Tenders</h1><p>Sorry, no notice matched this category.</p></body></html>'
        result, _ = self.run_sync({'': empty})
        self.assertEqual(result, {'district': 'Birbhum', 'records': 0, 'error': None})

    def test_one_pdf_attached_to_two_notices_keeps_the_first_and_the_page(self):
        twice = ROW.format(title='Newer notice', n=1, doc='202612090000001') + ROW.format(title='Older notice', n=2, doc='202612090000001')
        result, _ = self.run_sync({'': ('<html><body>' + HEAD + twice + ROW.format(title='Other', n=3, doc='202612090000003') +
                                        '</table></body></html>').encode()})
        self.assertEqual((result['records'], result['error']), (2, None))
        with catalog.connect() as db:
            titles = {row[0] for row in db.execute("SELECT json_extract(data,'$.title') FROM tenders WHERE json_extract(data,'$.district')='Birbhum'")}
        self.assertIn('Newer notice', titles)
        self.assertNotIn('Older notice', titles)

    def test_one_failing_district_does_not_stop_the_others(self):
        real = district_sources.import_district

        def flaky(district, contents, captured):
            if district == 'Birbhum':
                raise RuntimeError('unexpected')
            return real(district, contents, captured)
        opener = mock.Mock()
        opener.open.side_effect = lambda request, timeout=None: FakeResponse(page(1))
        with mock.patch.object(district_sources, 'import_district', side_effect=flaky), \
                mock.patch.object(district_sources, 'build_opener', return_value=opener), \
                mock.patch('sys.argv', ['x', '--district', 'Birbhum']), mock.patch('builtins.print') as shown:
            self.assertEqual(district_sources.main(), 1)  # non-zero exit tells the scheduler something failed
        self.assertIn('RuntimeError: unexpected', shown.call_args_list[0].args[0])
        self.assertEqual(self.last_run()[2][:12], 'RuntimeError')
        with mock.patch.object(district_sources, 'build_opener', return_value=opener), \
                mock.patch('sys.argv', ['x']), mock.patch('builtins.print'):
            self.assertEqual(district_sources.main(), 0)  # every other district still works

    def test_verification_on_a_later_page_preserves_processed_records(self):
        from services.api import manage, source_access
        before = self.tender_count()
        result, requests = self.run_sync({
            '': page(12, next_link='page/2/'),
            'page/2/': b'<h1>Verify you are human</h1>',
        })
        self.assertEqual(len(requests), 2)
        self.assertEqual(result['records'], 1)
        self.assertEqual(result['error'], source_access.BLOCKED_MESSAGE)
        self.assertEqual(self.tender_count(), before + 1)
        with catalog.connect() as db:
            self.assertEqual(manage.source_jobs(db, ['Birbhum'])[0]['state'], 'blocked')

    def test_http_error_with_verification_is_distinguished_from_generic_denial(self):
        from io import BytesIO
        from urllib.error import HTTPError
        from services.api import source_access
        url = district_sources.SOURCES['Birbhum']
        for content, expected in (
            (b'<form><input name="captchaAnswer"></form>', source_access.BLOCKED_MESSAGE),
            (b'<h1>Forbidden</h1>', 'HTTP Error 403: Forbidden'),
        ):
            opener = mock.Mock()
            opener.open.side_effect = HTTPError(url, 403, 'Forbidden', {}, BytesIO(content))
            with mock.patch.object(district_sources, 'build_opener', return_value=opener):
                self.assertEqual(district_sources.sync('Birbhum')['error'], expected)

    def test_document_verification_is_reported_without_retrying(self):
        from services.api import ai, source_access
        opener = mock.Mock()
        opener.open.return_value = FakeResponse(b'<title>Human verification</title>')
        with mock.patch.object(ai, 'build_opener', return_value=opener):
            with self.assertRaises(ai.DocumentError) as raised:
                ai.fetch_pdf('https://cdn.s3waas.gov.in/sample.pdf')
        self.assertEqual(raised.exception.message, source_access.BLOCKED_MESSAGE)
        opener.open.assert_called_once()

    def test_repeating_a_sync_does_not_duplicate_tenders(self):
        pages = {'': page(1, 2)}
        before = self.tender_count()
        self.run_sync(pages)
        self.run_sync(pages)
        self.assertEqual(self.tender_count() - before, 2)
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM source_runs').fetchone()[0], 2)


if __name__ == '__main__':
    unittest.main()
