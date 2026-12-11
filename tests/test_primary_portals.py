import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from unittest import mock

from fastapi.testclient import TestClient
from services.api import catalog, primary_portals as portals, registry, docread, manage, engine, tasks
from services.api.main import app


def detail(location='Bankura, West Bengal', source_id='wb-eprocurement', end='23-Dec-2026 06:55 PM', start='11-Dec-2026 06:55 PM'):
    identity='GEM/2026/B/123456' if source_id=='gem-bidplus' else '2026_TEST_12345_2'
    # The header columns and alternating critical-date cells reproduce the
    # public GePNIC detail markup observed on 11 December, with synthetic data.
    return f'''<html><body><div class="v-row"><div><span>Tender ID :</span></div><div>{identity}</div></div>
<div class="v-row"><div>Tender Title :</div><div>Repair of public office</div></div>
<div class="v-row"><div>Organisation Chain :</div><div>Example authority Kolkata</div></div>
<div class="v-row"><div>Tender Reference Number :</div><div>EX/2026/2</div></div>
<table><tr><td>Location</td><td>{location}</td><td>Pincode</td><td>722101</td></tr>
<tr><td>Published Date</td><td>{start}</td><td>Bid Opening Date</td><td>29-Dec-2026 01:00 PM</td></tr>
<tr><td>Bid Submission End Date</td><td>{end}</td></tr>
<tr><td>Tender Value in ₹</td><td>2,00,376</td><td>EMD Amount in ₹</td><td>4,008</td></tr></table>
<a href="javascript:void(0)">Tendernotice_1.pdf</a></body></html>'''.encode()


class PortalTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ,{'TENDERGURU_DB':folder.name+'/test.db','TENDERGURU_RATE_LIMIT':'off'}))
        catalog.initialize()

    def imported(self):
        with catalog.connect() as db:
            return [json.loads(data) for (data,) in db.execute("SELECT data FROM tenders WHERE id LIKE 'wb-eprocurement-%' OR id LIKE 'cppp-%' OR id LIKE 'gem-bidplus-%'")]

    def test_wb_detail_keeps_identity_exact_deadline_value_and_document_gate(self):
        result=portals.parse_capture('wb-eprocurement',detail(),'https://wbtenders.gov.in/#/TenderInfoDetails')
        self.assertEqual(result['imported'],1)
        row=self.imported()[0]
        self.assertEqual(row['district'],'Bankura')
        self.assertEqual(row['closes_at'],'2026-12-23T18:55:00+05:30')
        self.assertEqual(row['official'],'200376')
        self.assertEqual(row['emd'],'4008')
        self.assertEqual(row['document_access'],'portal_only')
        self.assertEqual(row['documents'],[])
        with catalog.connect() as db:
            self.assertNotIn(row['id'],[r['id'] for r in docread.candidates(db)])

    def test_explicit_deadline_time_closes_today_while_date_only_rows_stay_open(self):
        now=datetime.now(ZoneInfo('Asia/Kolkata'))
        row={'id':'time-test','title':'Test','opens':(now.date()-timedelta(days=2)).isoformat(),
             'closes':now.date().isoformat(),'closes_at':(now-timedelta(minutes=1)).isoformat()}
        self.assertEqual(catalog.decorate(dict(row))['status'],'Closed')
        row.pop('closes_at')
        self.assertEqual(catalog.decorate(dict(row))['status'],'Open')

    def test_repeat_capture_updates_stable_tender_and_retains_capture_provenance(self):
        for end in ('23-Dec-2026 06:55 PM','24-Dec-2026 06:55 PM'):
            portals.parse_capture('wb-eprocurement',detail(end=end),'https://wbtenders.gov.in/')
        self.assertEqual(len(self.imported()),1)
        self.assertEqual(self.imported()[0]['closes'],'2026-12-24')
        self.assertEqual(portals.overview()[0]['captures']['imported'],2)

    def test_separate_lots_with_same_reference_and_title_are_not_false_duplicates(self):
        for identity in (b'2026_TEST_12345_2',b'2026_TEST_12345_3'):
            portals.parse_capture('wb-eprocurement',detail().replace(b'2026_TEST_12345_2',identity),'https://wbtenders.gov.in/')
        with catalog.connect() as db:
            groups=manage.duplicate_groups(db)
        ids={row['id'] for row in self.imported()}
        self.assertFalse(any(any(r['id'] in ids for r in g['tenders']) for g in groups))

    def test_central_buyer_in_kolkata_does_not_prove_west_bengal_work_location(self):
        for source_id in ('cppp','gem-bidplus'):
            result=portals.parse_capture(source_id,detail(location='Unknown',source_id=source_id),portals.PORTALS[source_id]['url'])
            self.assertEqual(result['imported'],0)
            self.assertEqual(result['review_required'],1)
        self.assertEqual(self.imported(),[])

    def test_central_explicit_west_bengal_location_can_be_admitted(self):
        for source_id in ('cppp','gem-bidplus'):
            result=portals.parse_capture(source_id,detail(source_id=source_id),portals.PORTALS[source_id]['url'])
            self.assertEqual(result['imported'],1)

    def test_non_wb_central_work_is_excluded(self):
        result=portals.parse_capture('cppp',detail(location='New Delhi'),'https://eprocure.gov.in/nggepnic/')
        self.assertEqual(result['out_of_scope'],1)
        self.assertEqual(self.imported(),[])

    def test_wb_unknown_district_is_not_guessed_from_buyer_chain(self):
        portals.parse_capture('wb-eprocurement',detail(location='82 EXAMPLE ROAD'),'https://wbtenders.gov.in/')
        self.assertEqual(self.imported()[0]['district'],portals.UNKNOWN_DISTRICT)

    def test_missing_or_reversed_dates_are_reviewed(self):
        for end in ('Not available','01-Dec-2026 06:55 PM'):
            result=portals.parse_capture('wb-eprocurement',detail(end=end),'https://wbtenders.gov.in/')
            self.assertEqual(result['review_required'],1)
        self.assertEqual(self.imported(),[])

    def test_wrong_host_shell_or_invalid_identity_cannot_publish(self):
        with self.assertRaises(ValueError): portals.parse_capture('wb-eprocurement',detail(),'https://example.org')
        with self.assertRaises(ValueError): portals.parse_capture('cppp',b'<html><div id="app"></div></html>','https://eprocure.gov.in/nggepnic/')
        result=portals.parse_capture('wb-eprocurement',detail().replace(b'2026_TEST_12345_2',b'not an id'),'https://wbtenders.gov.in/')
        self.assertEqual(result['review_required'],1)
        self.assertEqual(self.imported(),[])

    def test_rendered_search_results_are_parsed_without_submitting_the_captcha(self):
        content=b'''<html><form><input name="captcha"></form><table><tr><th>e-Published Date</th><th>Bid Submission Closing Date</th><th>Title and Ref. No. / Tender ID</th></tr><tr><td>11-Dec-2026 06:55 PM</td><td>23-Dec-2026 06:55 PM</td><td>Repair of office 2026_TEST_12345_2</td></tr></table></html>'''
        result=portals.parse_capture('wb-eprocurement',content,'https://wbtenders.gov.in/')
        self.assertEqual(result['imported'],1)

    def test_import_requires_operator_and_status_never_claims_full_coverage(self):
        with TestClient(app) as client:
            payload={'source_id':'wb-eprocurement','source_url':'https://wbtenders.gov.in/','html':detail().decode()}
            self.assertEqual(client.post('/api/admin/portal-captures',json=payload).status_code,401)
            client.post('/api/session/signup',json={'email':'portal@example.test','password':'a long testing passphrase'})
            self.assertEqual(client.post('/api/admin/portal-captures',json=payload).status_code,403)
            with catalog.connect() as db:
                actor=db.execute('SELECT id FROM users WHERE email=?',('portal@example.test',)).fetchone()[0]
                db.execute('INSERT INTO admins VALUES (?)',(actor,))
            self.assertEqual(client.post('/api/admin/portal-captures',json=payload).json()['imported'],1)
            status=client.get('/api/portal-status').json()
            self.assertEqual(len(status),3)
            self.assertTrue(all(not item['coverage_complete'] for item in status))
            self.assertFalse(next(x for x in status if x['id']=='gem-bidplus')['public_latest'])

    def test_registry_routes_public_latest_collectors_without_marking_fully_integrated(self):
        for key in ('wb-eprocurement','cppp'):
            row=next(x for x in registry.SOURCES if x['id']==key)
            self.assertNotIn('access_state',row)
            self.assertEqual(row['coverage'],'partial')
            self.assertNotEqual(row['connector_status'],'integrated')
        self.assertEqual(next(x for x in registry.SOURCES if x['id']=='cppp')['tender_listing_url'],'https://eprocure.gov.in/nggepnic/')

    def test_old_generic_frontier_cannot_bypass_portal_interval_or_loop_forever(self):
        key='wb-eprocurement'
        with catalog.connect() as db:
            db.execute('INSERT INTO collection_frontier(source_id,url,depth) VALUES (?,?,0)',(key,'https://wbtenders.gov.in/old'))
        engine.record_source(key,{'state':'partial','pages':1})
        self.assertGreater(engine.source_wait(key),0)
        job=engine.enqueue('source',key)
        lock=mock.Mock();lock.acquire.return_value=True
        redis=mock.Mock();redis.lock.return_value=lock
        with mock.patch.object(tasks,'connection',return_value=redis),mock.patch.object(tasks,'work',return_value={'state':'partial','pages':1}):
            tasks.execute(job)
        with catalog.connect() as db:
            self.assertEqual(db.execute('SELECT state FROM engine_jobs WHERE id=?',(job,)).fetchone()[0],'succeeded')

    def test_priority_dispatch_skips_duplicate_primary_aliases(self):
        selected=[row for row in registry.SOURCES if row['id'] in {'cppp','scope-0-4-0-0'}]
        with mock.patch.object(registry,'SOURCES',selected):
            self.assertEqual(tasks.work({'kind':'sources'})['queued_sources'],1)

    def test_scope_transition_preserves_old_hold_evidence_and_never_releases_new_holds_on_restart(self):
        engine.record_source('cppp',{'state':'human_verification','pages':0,'detail':'Old login route'})
        activated=portals.activate_public_collectors()
        self.assertIn('cppp',activated)
        self.assertTrue(engine.eligible('cppp'))
        engine.record_source('cppp',{'state':'human_verification','pages':0,'detail':'New public route gate'})
        self.assertEqual(portals.activate_public_collectors(),[])
        self.assertFalse(engine.eligible('cppp'))
        with catalog.connect() as db:
            evidence=json.loads(db.execute('SELECT data FROM engine_snapshots WHERE kind=?',('public-portal-v1:cppp',)).fetchone()[0])
        self.assertEqual(evidence['previous_review'][1],'Old login route')
