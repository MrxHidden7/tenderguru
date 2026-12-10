import json
import os
import tempfile
import unittest
from unittest import mock
from urllib.parse import urlsplit

from services.api import ai, catalog, documents, engine, registry, source_fetch
from tests.test_source_fetch import TABLE, SOURCE, Client


class RouteTests(unittest.TestCase):
    def test_observed_routes_stay_on_the_registered_authority(self):
        applied = [row for row in registry.SOURCES if row.get('publication_route')]
        self.assertGreater(len(applied), 50)
        for source in applied:
            base = source.get('base_url') or source['tender_listing_url']
            route = source['tender_listing_url']
            self.assertEqual(urlsplit(route).hostname.removeprefix('www.'), urlsplit(base).hostname.removeprefix('www.'))
            self.assertEqual(source['connector_status'], 'not_integrated')
        kolkata = next(row for row in applied if row.get('scope_district') == 'Kolkata')
        self.assertEqual(source_fetch.seeds(kolkata)[0], 'https://kolkatacollectorate.wb.gov.in/notices/')

    def test_quarantined_and_restricted_domains_are_not_document_sources(self):
        for host in ('hrbc.in', 'wbbpe.org', 'wbtenders.gov.in'):
            self.assertNotIn(host, source_fetch.document_hosts())

    def test_extensionless_pdf_and_query_filename_hints(self):
        self.assertEqual(source_fetch.document_extension('https://wbphed.gov.in/en/tenders/get-pdf/abc'), '.pdf')
        self.assertEqual(source_fetch.document_extension('https://example.gov.in/download?filename=notice.PDF'), '.pdf')
        self.assertIsNone(source_fetch.document_extension('https://example.gov.in/login'))
        page = '<li>Tender for Bankura roads <a href="/en/tenders/get-pdf/abc">Download PDF</a></li>'
        _, docs = source_fetch.links_and_documents(page, 'https://wbphed.gov.in/en/tenders', SOURCE)
        self.assertEqual(len(docs), 1)
        ai.check_document_url(docs[0]['url'])
        with self.assertRaises(ai.DocumentError):
            ai.check_document_url('https://unregistered.example/get-pdf/abc')


class PagingTests(unittest.TestCase):
    def setUp(self):
        self.folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_DB': self.folder + '/t.db'}))
        catalog.initialize()

    def test_six_pages_resume_without_depth_cutoff_or_fresh_page_repeats(self):
        pages = {}
        for number in range(1, 7):
            url = 'https://example.gov.in/notices' + ('?page=' + str(number) if number > 1 else '')
            page = TABLE.replace('/files/notice.pdf', '/files/notice' + str(number) + '.pdf')
            if number < 6:
                page += '<a rel="next" href="?page=' + str(number + 1) + '">Next</a>'
            pages[url] = page
        client = Client(pages)
        source = SOURCE | {'base_url': 'https://example.gov.in/notices'}
        for _ in range(3):
            result = source_fetch.collect(source, client=client, max_pages=2)
        self.assertEqual((len(client.requested), len(set(client.requested))), (6, 6))
        self.assertEqual(result['pending'], 0)
        with catalog.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM tenders WHERE id LIKE 'public-%'").fetchone()[0], 6)
            self.assertEqual(db.execute('SELECT MAX(depth) FROM collection_frontier').fetchone()[0], 0)

    def test_departmental_date_headers_and_extensionless_document(self):
        page = TABLE.replace('Publish date', 'Tender Start Date').replace('Closing date', 'Tender End Date').replace('/files/notice.pdf', '/en/tenders/get-pdf/id1')
        result = source_fetch.collect(SOURCE, client=Client({'https://example.gov.in': page}))
        self.assertEqual(result['imported'], 1)

    def test_revisit_does_not_reset_a_pdf_admitted_intake_record(self):
        source_fetch.collect(SOURCE, client=Client({'https://example.gov.in': TABLE.replace('Bankura', 'unknown')}))
        with catalog.connect() as db:
            db.execute("UPDATE collection_intake SET state='imported'")
            db.execute('UPDATE collection_frontier SET checked_at=NULL')
        source_fetch.collect(SOURCE, client=Client({'https://example.gov.in': TABLE.replace('Bankura', 'unknown')}))
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT state FROM collection_intake').fetchone()[0], 'imported')

    def test_corrigendum_checks_include_publishers_with_no_indexed_corrigenda(self):
        from services.api import tasks
        source = next(row for row in registry.SOURCES if row.get('publication_route') and not row.get('access_state'))
        with mock.patch.object(tasks.registry, 'SOURCES', [source]), mock.patch.object(engine, 'eligible', return_value=True), mock.patch.object(engine, 'enqueue') as enqueue:
            self.assertEqual(tasks.work({'kind': 'corrigenda'})['queued_sources'], 1)
        enqueue.assert_called_once_with('source', source['id'])

    def test_oversized_source_limits_are_bounded(self):
        with self.assertRaises(ValueError):
            source_fetch.Client('https://example.gov.in', max_bytes=9_000_000)

    def test_scheduler_work_is_published_before_an_older_document_backlog(self):
        from services.api import tasks
        document = engine.enqueue('document', 'https://bankura.gov.in/old.pdf', now=1)
        current = engine.enqueue('sources', now=2)
        with mock.patch.object(tasks.execute, 'apply_async') as deliver:
            self.assertEqual(tasks.publish(), 2)
        calls = deliver.call_args_list
        self.assertEqual(calls[0].kwargs['args'], [current])
        self.assertEqual(calls[0].kwargs['priority'], 0)
        self.assertEqual(calls[1].kwargs['args'], [document])
        self.assertGreater(calls[1].kwargs['priority'], calls[0].kwargs['priority'])

    def test_live_documents_precede_archive_urls(self):
        from services.api import tasks
        records = []
        for name, opens, closes in [('z-live', '2026-12-01', '2099-12-31'), ('a-old', '2020-01-01', '2020-01-02')]:
            records.append({'id': name, 'title': 'Tender', 'reference': name, 'department': 'Unclassified',
                            'district': 'Bankura', 'opens': opens, 'closes': closes,
                            'document': 'https://bankura.gov.in/' + name + '.pdf', 'source': 'https://bankura.gov.in'})
        with catalog.connect() as db:
            db.execute('DELETE FROM tenders')
            db.executemany('INSERT INTO tenders VALUES (?,?)', [(row['id'], json.dumps(row)) for row in records])
        self.assertTrue(tasks.document_urls()[0].endswith('z-live.pdf'))

    def test_extensionless_download_requires_a_real_pdf(self):
        import httpx
        import pymupdf
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((50, 50), 'Tender for Bankura roads')
            valid = pdf.tobytes()
        native = httpx.Client
        url = 'https://wbphed.gov.in/en/tenders/get-pdf/test-id'
        for body, allowed in [(valid, True), (b'<html>Login required</html>', False)]:
            transport = httpx.MockTransport(lambda request: httpx.Response(200, content=body))
            with mock.patch.object(httpx, 'Client', side_effect=lambda **kwargs: native(transport=transport, trust_env=False)), mock.patch.object(source_fetch, 'public_host'):
                if allowed:
                    data, extension, _ = documents.fetch(url)
                    self.assertEqual(extension, '.pdf')
                    self.assertEqual(data, valid)
                else:
                    with self.assertRaises(ValueError):
                        documents.fetch(url)

    def test_ambiguous_departmental_date_is_retained_for_review(self):
        result = source_fetch.collect(SOURCE, client=Client({'https://example.gov.in': TABLE.replace('10/12/2026', '10/12/2026 revised 11/12/2026')}))
        self.assertEqual(result['imported'], 0)
        self.assertEqual(result['candidates'], 1)
