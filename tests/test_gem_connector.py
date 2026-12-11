import io
import json
import os
import tempfile
import unittest
from email.message import Message
from unittest import mock
from urllib.parse import parse_qs

from services.api import catalog, engine, gem_connector as gem, primary_portals, source_fetch


def doc(identifier=101, ministry='State_of_West_Bengal'):
    return {'b_id':identifier,'b_bid_number':['GEM/2026/B/'+str(identifier)],'b_bid_type':1,
            'b_status':1,'b_category_name':['Office computers'],'bbt_title':'Supply of computers',
            'ba_official_details_minName':ministry,'ba_official_details_deptName':'Example Department',
            'final_start_date_sort':'2026-12-11T08:30:00Z','final_end_date_sort':'2026-12-23T17:00:00Z'}


class Reply(io.BytesIO):
    def __init__(self,data):
        super().__init__(json.dumps(data).encode());self.headers=Message();self.headers['Content-Type']='application/json'


class Client:
    def __init__(self,total=25):
        self.total=total;self.requests=[];self.policy=[];self.token='A'*32;self.mutate=lambda value:value
    def get(self,url):
        return ('<html><script>var data={"csrf_bd_gem_nk":"'+self.token+'"};</script></html>').encode(),url,'text/html'
    def validate(self,url):
        if url!=gem.ENDPOINT:raise AssertionError(url)
    def check_policy(self,url):self.policy.append(url)
    def throttle(self):pass
    def open(self,url,*,data,headers):
        form=parse_qs(data.decode());payload=json.loads(form['payload'][0]);page=payload['page']
        self.requests.append((form,headers))
        body={'code':200,'response':{'response':{'numFound':self.total,'start':(page-1)*10,
              'docs':[doc(page*100+1)] if self.total else []}}}
        return Reply(self.mutate(body))


class GemTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ,{'TENDERGURU_DB':folder.name+'/test.db'}));catalog.initialize()

    def rows(self):
        with catalog.connect() as db:return [json.loads(data) for (data,) in db.execute("SELECT data FROM tenders WHERE id LIKE 'gem-bidplus-%'")]

    def test_pages_resume_and_refresh_csrf_without_persisting_tokens(self):
        client=Client();first=gem.collect(client=client,max_pages=1)
        self.assertEqual(first['continue_after'],30)
        self.assertEqual(first['pending_pages'],2)
        self.assertEqual(json.loads(client.requests[0][0]['payload'][0])['page'],1)
        self.assertEqual(client.requests[0][0]['csrf_bd_gem_nk'],['A'*32])
        client.token='B'*32
        second=gem.collect(client=client,max_pages=5)
        self.assertNotIn('continue_after',second)
        self.assertEqual(second['pending_pages'],0)
        self.assertEqual([json.loads(form['payload'][0])['page'] for form,_ in client.requests],[1,2,3])
        self.assertEqual(client.requests[1][0]['csrf_bd_gem_nk'],['B'*32])
        with catalog.connect() as db:
            values=[row[0] for row in db.execute('SELECT data FROM portal_captures')]
            self.assertEqual(db.execute('SELECT next_page FROM portal_progress').fetchone()[0],1)
        self.assertFalse(any('A'*32 in value or 'B'*32 in value for value in values))
        self.assertEqual(len(self.rows()),3)
        self.assertEqual(len(client.policy),3)

    def test_saved_rendered_card_uses_published_markup_and_keeps_location_uncertain(self):
        content=b'''<html><div id="bidCard"><div class="card"><p class="bid_no"><a class="bid_no_hover" href="/showbidDocument/101">GEM/2026/B/101</a></p><div class="card-body"><div class="col-md-4"><div class="row"><strong>Items:</strong> Office computers</div></div><div class="col-md-5"><div>Department Name And Address:</div><div>State of West Bengal Example Authority</div></div><span class="start_date">11-12-2026 8:30 AM</span><span class="end_date">23-12-2026 5:00 PM</span></div></div></div></html>'''
        result=primary_portals.parse_capture('gem-bidplus',content,gem.ROOT)
        self.assertEqual(result['imported'],1)
        self.assertEqual(self.rows()[0]['district'],primary_portals.UNKNOWN_DISTRICT)
        self.assertEqual(self.rows()[0]['document'],'https://bidplus.gem.gov.in/showbidDocument/101')

    def test_explicit_wb_buyer_does_not_invent_execution_district_or_time_zone(self):
        gem.collect(client=Client(total=1))
        row=self.rows()[0]
        self.assertEqual(row['scope_basis'],'west_bengal_purchasing_authority')
        self.assertFalse(row['work_location_verified'])
        self.assertEqual(row['district'],primary_portals.UNKNOWN_DISTRICT)
        self.assertNotIn('closes_at',row)
        self.assertEqual(row['portal_end_raw'],'2026-12-23T17:00:00Z')
        self.assertEqual(row['documents'],['https://bidplus.gem.gov.in/showbidDocument/101'])
        self.assertEqual(source_fetch.document_extension(row['document']),'.pdf')

    def test_keyword_match_with_other_ministry_is_retained_for_location_review(self):
        client=Client(total=1)
        client.mutate=lambda body:dict(body,response={'response':{'numFound':1,'start':0,'docs':[doc(ministry='Ministry of Defence')]}})
        result=gem.collect(client=client)
        self.assertEqual(result['review_required'],1)
        self.assertEqual(self.rows(),[])
        with catalog.connect() as db:
            self.assertEqual(db.execute("SELECT state FROM collection_intake WHERE source_id='gem-bidplus'").fetchone()[0],'extraction_required')

    def test_html_auction_schedule_is_not_mislabeled_as_a_pdf(self):
        record=doc();record.update(b_bid_type=[2],b_eval_type=[1],b_bid_number=['GEM/2026/R/101'])
        item=gem.items([record])[0]
        self.assertEqual(item['public_document_url'],'')
        self.assertEqual(item['bid_kind'],'reverse_auction')

    def test_cancelled_bid_is_not_admitted_as_active(self):
        record=doc();record['b_status']=5
        item=gem.items([record])[0]
        primary_portals.admit('gem-bidplus',[item],json.dumps(record).encode(),gem.ROOT)
        self.assertEqual(catalog.decorate(self.rows()[0])['status'],'Cancellation notice')

    def test_changed_schema_or_ignored_pagination_pauses_without_import(self):
        for mutate in (lambda value:{'code':403},
                       lambda value:{'code':200,'response':{'response':{'numFound':20,'start':999,'docs':[doc()]}}}):
            client=Client();client.mutate=mutate
            with self.assertRaises(source_fetch.AccessError):gem.collect(client=client)
        self.assertEqual(self.rows(),[])

    def test_missing_fresh_csrf_does_not_use_uploaded_or_old_token(self):
        client=Client();client.get=lambda url:(b'<html>No token</html>',url,'text/html')
        with self.assertRaises(source_fetch.AccessError):gem.collect(client=client)
        self.assertEqual(client.requests,[])

    def test_captcha_or_robots_block_is_not_retried_through_another_client(self):
        client=Client();client.check_policy=mock.Mock(side_effect=source_fetch.AccessError('robots_disallowed','Denied'))
        with self.assertRaises(source_fetch.AccessError):gem.collect(client=client)
        self.assertEqual(client.requests,[])

    def test_active_backfill_can_continue_but_failures_still_back_off(self):
        result=gem.collect(client=Client(total=30),max_pages=1)
        engine.record_source('gem-bidplus',result)
        self.assertEqual(engine.source_wait('gem-bidplus'),0)
        engine.record_source('gem-bidplus',{'state':'http_error','pages':0})
        self.assertGreater(engine.source_wait('gem-bidplus'),0)

    def test_document_routes_reject_non_numeric_ids_and_schedules(self):
        for url in ('https://bidplus.gem.gov.in/showbidDocument/101/extra',
                    'https://bidplus.gem.gov.in/list-ra-schedules/101',
                    'https://example.org/showbidDocument/101'):
            self.assertNotEqual(source_fetch.document_extension(url),'.pdf')
