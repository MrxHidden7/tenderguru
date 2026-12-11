import io
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest import mock
import zipfile

import pymupdf
from fastapi.testclient import TestClient

from services.api import award_extract, browser_capture, catalog, documents, engine, registry
from services.api.main import app


def pdf(text='Notice inviting tender for Bankura road works'):
    with pymupdf.open() as doc:
        doc.new_page().insert_text((50, 100), text)
        return doc.tobytes()


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_DB': folder.name + '/engine.sqlite3',
                          'TENDERGURU_DOCUMENT_DIR': folder.name + '/documents', 'TENDERGURU_DOCUMENT_BUCKET': '',
                          'TENDERGURU_OCR': '0', 'TENDERGURU_RATE_LIMIT': 'off'}))
        catalog.initialize()
        self.source = next(row['id'] for row in registry.SOURCES if row.get('district'))


class JobTests(Base):
    def test_unvisited_pages_continue_without_overriding_backoff_or_verification(self):
        with catalog.connect() as db:
            db.execute('INSERT INTO collection_frontier(source_id,url,depth) VALUES (?,?,0)',
                       (self.source, 'https://example.gov.in/page/2'))
        engine.record_source(self.source, {'state':'partial','pages':1}, now=1000)
        self.assertEqual(engine.source_wait(self.source, now=1001), 0)
        engine.record_source(self.source, {'state':'http_error','pages':0}, now=1001)
        self.assertGreater(engine.source_wait(self.source, now=1002), 0)
        engine.record_source(self.source, {'state':'human_verification','pages':0}, now=1002)
        self.assertIsNone(engine.source_wait(self.source, now=100000))

    def test_enqueue_deduplicates_and_claim_is_exclusive(self):
        first = engine.enqueue('source', self.source, now=1000)
        self.assertEqual(first, engine.enqueue('source', self.source, now=1001))
        job = engine.claim(first, now=1001)
        self.assertEqual(job['attempts'], 1)
        self.assertIsNone(engine.claim(first, now=1001))
        self.assertEqual(engine.finish(job, 'succeeded', now=1002), 1)

    def test_expired_worker_cannot_complete_reclaimed_job(self):
        key = engine.enqueue('source', self.source, now=1000)
        old = engine.claim(key, now=1000)
        self.assertEqual(engine.recover(now=2000), 1)
        fresh = engine.claim(key, now=2001)
        self.assertEqual(engine.finish(old, 'succeeded', now=2002), 0)
        self.assertEqual(engine.finish(fresh, 'succeeded', now=2002), 1)

    def test_retries_back_off_and_host_contention_does_not_consume_attempts(self):
        key = engine.enqueue('source', self.source, now=1000)
        job = engine.claim(key, now=1000)
        engine.finish(job, 'failed', now=1001)
        self.assertIsNone(engine.claim(key, now=1100))
        job = engine.claim(key, now=1200)
        self.assertEqual(job['attempts'], 2)
        engine.defer(job)
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT attempts,state FROM engine_jobs WHERE id=?', (key,)).fetchone(), (1, 'queued'))

    def test_verification_pauses_until_an_administrator_requests_retry(self):
        engine.record_source(self.source, {'state':'human_verification','detail':'CAPTCHA form','pages':0}, now=1000)
        self.assertFalse(engine.eligible(self.source, now=100000))
        engine.request_retry(self.source, 42)
        self.assertTrue(engine.eligible(self.source))
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT state,reviewed_by FROM engine_verifications').fetchone(), ('retry_requested',42))

    def test_circuit_breaker_recovers_after_backoff(self):
        engine.record_source(self.source, {'state':'http_error','detail':'503','pages':0}, now=1000)
        self.assertFalse(engine.eligible(self.source, now=1100))
        self.assertTrue(engine.eligible(self.source, now=5000))
        engine.record_source(self.source, {'state':'collected','pages':1}, now=1500)
        self.assertFalse(engine.eligible(self.source, now=1501))
        self.assertTrue(engine.eligible(self.source, now=6000))

    def test_unknown_sources_cannot_be_enqueued(self):
        with self.assertRaises(ValueError): engine.enqueue('source', 'not-real')


class DocumentTests(Base):
    def test_labelled_pdf_can_be_admitted_without_guessing_dates_or_district(self):
        url='https://bankura.gov.in/verified.pdf'
        with catalog.connect() as db:
            db.execute('INSERT INTO collection_intake VALUES (?,?,?,?,?,?,?,?,?)',
                       ('intake',self.source,url,'https://bankura.gov.in','Notice','Published tender','2026-12-10','2026-12-10','extraction_required'))
        result=documents.store(url,pdf('NOTICE INVITING TENDER\nPublication date: 10/12/2026\nClosing date: 24/12/2026\nTender reference: ABC-123\nDistrict: Bankura\nName of work: Road repair'),'.pdf')
        self.assertEqual(result['notice']['state'],'imported')
        with catalog.connect() as db:
            row=json.loads(db.execute('SELECT data FROM tenders WHERE id=?',(result['notice']['id'],)).fetchone()[0])
            self.assertEqual(row['closes'],'2026-12-24')
            self.assertEqual(row['document_basis']['fields']['closes']['page'],1)

    def test_pdf_versions_and_cached_text_are_persisted(self):
        url='https://bankura.gov.in/test.pdf'
        first=documents.store(url,pdf('First official notice'),'.pdf')
        second=documents.store(url,pdf('Second official notice'),'.pdf')
        self.assertNotEqual(first['hash'],second['hash'])
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM stored_documents').fetchone()[0],2)
            self.assertIn('Second official notice',db.execute('SELECT pages FROM document_text WHERE url=?',(url,)).fetchone()[0])
        kind,path=documents.download(first['id'])
        self.assertEqual(kind,'local')
        self.assertTrue(path.read_bytes().startswith(b'%PDF'))

    def test_unchanged_hash_does_not_upload_again(self):
        url='https://bankura.gov.in/test.pdf'; data=pdf()
        with mock.patch.dict(os.environ, {'TENDERGURU_DOCUMENT_BUCKET':'test-bucket'}):
            s3=mock.Mock()
            first=documents.store(url,data,'.pdf',s3=s3)
            second=documents.store(url,data,'.pdf',s3=s3)
            self.assertEqual(first['id'],second['id'])
            s3.put_object.assert_called_once()
            self.assertEqual(s3.put_object.call_args.kwargs['ServerSideEncryption'],'AES256')

    def test_invalid_or_unsafe_archives_are_rejected(self):
        with self.assertRaises(Exception): documents.validate(b'%PDF-fake','.pdf')
        with self.assertRaises(ValueError): documents.validate(b'<html>login</html>','.pdf')
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as z:z.writestr('../outside.txt','bad')
        with self.assertRaises(ValueError): documents.validate(buffer.getvalue(),'.zip')

    def test_docx_extracts_without_running_macros(self):
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as z:
            z.writestr('word/document.xml','<document><p>Bankura tender notice</p></document>')
        documents.validate(buffer.getvalue(),'.docx')
        pages,state=documents.extract(buffer.getvalue(),'.docx')
        self.assertEqual(state,'extracted')
        self.assertIn('Bankura tender notice',pages[0])

    @unittest.skipUnless(__import__('shutil').which('tesseract'),'Tesseract is not installed')
    def test_scanned_pdf_uses_real_tesseract(self):
        with pymupdf.open(stream=pdf('TENDER NOTICE BANKURA'),filetype='pdf') as original:
            image=original[0].get_pixmap(matrix=pymupdf.Matrix(2,2)).tobytes('png')
        with pymupdf.open() as scan:
            page=scan.new_page(); page.insert_image(page.rect,stream=image)
            pages=documents.pdf_pages(scan.tobytes(),ocr=True)
        self.assertIn('NOTICE',pages[0].upper())

    def test_failed_download_is_recorded(self):
        with mock.patch.object(documents,'fetch',side_effect=ValueError('not a PDF')):
            with self.assertRaises(ValueError): documents.synchronize('https://bankura.gov.in/a.pdf')
        with catalog.connect() as db:
            self.assertIn('not a PDF',db.execute('SELECT detail FROM document_failures').fetchone()[0])

    def test_304_reuses_stored_version(self):
        url='https://bankura.gov.in/a.pdf'; saved=documents.store(url,pdf(),'.pdf')
        with mock.patch.object(documents,'fetch',return_value=(None,'.pdf',{})):
            result=documents.synchronize(url)
        self.assertEqual(result['id'],saved['id'])
        self.assertTrue(result['unchanged'])


class BrowserTests(Base):
    def test_profiles_do_not_allow_verification_controls(self):
        with self.assertRaises(ValueError):
            browser_capture.validate_profile({'mode':'seleniumbase','actions':[{'kind':'click','selector':'#captcha'}]})
        profile={'mode':'playwright','actions':[{'kind':'select','selector':'#district','value':'Bankura'}]}
        self.assertEqual(browser_capture.validate_profile(profile),profile)

    def test_human_gate_never_falls_back_to_another_browser(self):
        response=mock.Mock(stdout=json.dumps({'state':'human_verification','error':'Verification required'}).encode())
        with mock.patch.object(browser_capture,'run_capture',return_value=response) as process:
            with self.assertRaises(Exception): browser_capture.isolated_capture(self.source,'https://bankura.gov.in',{'mode':'auto'})
            self.assertEqual(process.call_count,1)

    def test_browser_crash_can_fall_back_and_parse_logged_output(self):
        failed=mock.Mock(stdout=b'')
        success=mock.Mock(stdout=b'Browser started\n'+json.dumps({'html':'<html>Rendered</html>','url':'https://bankura.gov.in'}).encode())
        with mock.patch.object(browser_capture,'run_capture',side_effect=[failed,success]):
            body,_,_=browser_capture.isolated_capture(self.source,'https://bankura.gov.in',{'mode':'auto'})
        self.assertIn(b'Rendered',body)


class AwardTests(Base):
    def add(self, text):
        with catalog.connect() as db:
            raw=db.execute('SELECT data FROM tenders LIMIT 1').fetchone()[0]
            row=json.loads(raw); row['notice_type']='Award notice'
            db.execute('UPDATE tenders SET data=? WHERE id=?',(json.dumps(row),row['id']))
            db.execute('INSERT OR REPLACE INTO document_text VALUES (?,?,?,?)',(row['document'],'abc',json.dumps([text]),'2026-12-10'))

    def test_explicit_winner_is_saved_with_page_quote(self):
        self.add('AWARD OF CONTRACT\nName of successful bidder: Example Works Limited\n')
        self.assertEqual(award_extract.run()['extracted'],1)
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT page,quote FROM automatic_award_evidence').fetchone(),(1,'Name of successful bidder: Example Works Limited'))

    def test_ambiguous_or_pending_winner_is_not_published(self):
        self.add('Name of successful bidder: To be announced\n')
        result=award_extract.run()
        self.assertEqual((result['extracted'],result['review_required']),(0,1))


class ApiTests(Base):
    def test_public_counts_distinguish_active_index_from_unknown_statewide_total(self):
        self.client.delete('/api/session')
        data = self.client.get('/api/catalogue-status').json()
        self.assertEqual(data['indexed_active'], data['statuses'].get('Open',0) + data['statuses'].get('Upcoming',0))
        self.assertEqual(data['indexed_notices'], sum(data['statuses'].values()))
        self.assertIsNone(data['statewide_total'])
        self.assertFalse(data['coverage_complete'])
        self.assertFalse(data['runtime']['worker']['recent'])
        self.assertEqual(len(data['release']), 16)
        engine.snapshot('worker', {'private': 'not public'})
        self.assertTrue(self.client.get('/api/catalogue-status').json()['runtime']['worker']['recent'])
        self.assertNotIn('private', self.client.get('/api/catalogue-status').text)

    def setUp(self):
        super().setUp()
        self.client=self.enterContext(TestClient(app))
        self.client.post('/api/session/signup',json={'email':'engine@example.test','password':'a long testing passphrase'})

    def grant(self):
        with catalog.connect() as db:
            uid=db.execute('SELECT id FROM users WHERE email=?',('engine@example.test',)).fetchone()[0]
            db.execute('INSERT OR IGNORE INTO admins VALUES (?)',(uid,))

    def test_operator_controls_are_protected_and_retry_is_queued(self):
        path='/api/admin/extraction-engine'
        self.assertEqual(self.client.get(path).status_code,403)
        self.grant()
        self.assertEqual(self.client.get(path).status_code,200)
        self.assertEqual(self.client.post(path+'/'+self.source+'/retry').status_code,202)
        profile={'mode':'seleniumbase','actions':[]}
        self.assertEqual(self.client.put(path+'/'+self.source+'/connector',json=profile).status_code,200)
        self.assertEqual(self.client.get(path).json()['connectors'][self.source],profile)

    def test_stored_public_document_can_be_downloaded(self):
        saved=documents.store('https://bankura.gov.in/test.pdf',pdf(),'.pdf')
        result=self.client.get('/api/stored-documents/'+saved['id'])
        self.assertEqual(result.status_code,200)
        self.assertTrue(result.content.startswith(b'%PDF'))


class TaskTests(Base):
    def test_source_backfill_retains_same_job_until_unvisited_pages_are_drained(self):
        from services.api import tasks
        lock=mock.Mock(); lock.acquire.return_value=True
        redis=mock.Mock(); redis.lock.return_value=lock
        key=engine.enqueue('source', self.source)
        with catalog.connect() as db:
            db.execute('INSERT INTO collection_frontier(source_id,url,depth) VALUES (?,?,0)',
                       (self.source,'https://example.gov.in/page/2'))
        engine.record_source(self.source, {'state':'partial','pages':1})
        with mock.patch.object(tasks,'connection',return_value=redis), mock.patch.object(tasks,'work',return_value={'state':'partial','pages':1}):
            tasks.execute(key)
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT state,attempts,detail FROM engine_jobs WHERE id=?',(key,)).fetchone(),
                             ('queued',0,'Continuing unvisited source pages'))

    def test_poll_delay_keeps_job_queued_without_consuming_retry_attempts(self):
        from services.api import tasks
        lock=mock.Mock(); lock.acquire.return_value=True
        redis=mock.Mock(); redis.lock.return_value=lock
        key=engine.enqueue('source', self.source)
        with mock.patch.object(tasks,'connection',return_value=redis), mock.patch.object(tasks,'work',return_value={'state':'deferred','delay':3600}):
            self.assertEqual(tasks.execute(key)['state'], 'deferred')
        with catalog.connect() as db:
            state, attempts, due = db.execute('SELECT state,attempts,available FROM engine_jobs WHERE id=?',(key,)).fetchone()
        self.assertEqual((state, attempts), ('queued', 0))
        self.assertGreater(due, time.time() + 3500)

    def test_hourly_dispatch_does_not_skip_sources_with_future_poll_deadlines(self):
        from services.api import tasks, source_fetch
        source = next(s for s in registry.SOURCES if s.get('district') and source_fetch.seeds(s))
        engine.record_source(source['id'], {'state':'collected','pages':1})
        self.assertFalse(engine.eligible(source['id']))
        with mock.patch.object(registry, 'SOURCES', [source]):
            self.assertEqual(tasks.work({'kind':'sources'})['queued_sources'], 1)
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT state FROM engine_jobs WHERE source_id=?',(source['id'],)).fetchone()[0], 'queued')

    def test_district_worker_uses_resumable_collector_and_records_health(self):
        from services.api import tasks, source_fetch
        source = next(s for s in registry.SOURCES if s.get('district') and source_fetch.seeds(s))
        result = {'state':'partial','pages':12,'imported':7,'checked_at':'2026-12-11T00:00:00+00:00'}
        with mock.patch.object(source_fetch,'collect',return_value=result) as collect, mock.patch.object(browser_capture,'HybridClient'):
            self.assertEqual(tasks.source_job(source['id']), result)
        self.assertEqual(collect.call_args.args[0]['id'], source['id'])
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT records,error FROM source_runs WHERE district=?',(source['district'],)).fetchone(), (7,None))

    def test_all_requested_schedules_exist(self):
        from services.api.tasks import app as celery
        for kind,seconds in engine.INTERVALS.items():
            self.assertEqual(celery.conf.beat_schedule[kind]['schedule'],seconds)

    def test_local_task_claims_finishes_and_duplicate_delivery_does_not_run(self):
        from services.api import tasks
        lock=mock.Mock(); lock.acquire.return_value=True
        redis=mock.Mock(); redis.lock.return_value=lock
        key=engine.enqueue('closed')
        with mock.patch.object(tasks,'connection',return_value=redis):
            result=tasks.execute(key)
            self.assertIn('Closed',result)
            self.assertEqual(tasks.execute(key),{'state':'already_claimed'})
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT state FROM engine_jobs WHERE id=?',(key,)).fetchone()[0],'succeeded')
