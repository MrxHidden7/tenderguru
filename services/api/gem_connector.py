"""GeM's public bid search contract, observed in the user-supplied page.

Uses ordinary cookies/CSRF and published pagination, not a CAPTCHA solver.
No token from an uploaded page is reused or persisted. A live server acceptance
run remains necessary; development tests use synthetic responses.
"""
import json
import math
import re
import time
from datetime import datetime
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.parse import urljoin
from lxml import html

from . import catalog, primary_portals as portals, source_fetch
from .source_access import requires_human_verification

ROOT='https://bidplus.gem.gov.in/all-bids'
ENDPOINT='https://bidplus.gem.gov.in/all-bids-data'
SOURCE='gem-bidplus'


def captured_items(content):
    """Read the rendered cards whose markup is defined by GeM's published page."""
    tree=html.fromstring(content)
    output=[]
    for card in tree.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," card ")]'):
        bids=[link for link in card.xpath('.//a[contains(concat(" ",normalize-space(@class)," ")," bid_no_hover ")]')
              if re.fullmatch(r'GEM/\d{4}/[BR]/\d+',' '.join(link.text_content().split()))]
        if not bids:continue
        current=bids[-1];bid=' '.join(current.text_content().split())
        authority_nodes=card.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," col-md-5 ")]')
        authority=' '.join(' '.join(authority_nodes[0].itertext()).split()) if authority_nodes else ''
        authority=authority.removeprefix('Department Name And Address:').strip()
        wb=bool(re.search(r'\bwest\s+bengal\b',authority,re.I))
        item=card.xpath('.//strong[normalize-space(text())="Items:"]')
        category=''
        if item:
            parent=item[0].getparent()
            full=parent.xpath('.//a/@data-content')
            category=full[0] if full else ' '.join(parent.text_content().split()).removeprefix('Items:').strip()
        start=' '.join(card.xpath('string(.//span[@class="start_date"])').split())
        end=' '.join(card.xpath('string(.//span[@class="end_date"])').split())
        url=urljoin(ROOT,current.get('href',''))
        output.append({'portal_tender_id':bid,'reference':bid,'title':category,'authority':authority,
                       'opens':start,'closes':end,'location':'','state':'West Bengal' if wb else '',
                       'scope_basis':'west_bengal_purchasing_authority' if wb else 'keyword_match_only',
                       'work_location_verified':False,'public_document_url':url,
                       'notice_type':'Cancellation notice' if 'Bid Cancelled' in card.text_content() else 'Tender notice'})
    return output


def date_text(value):
    if isinstance(value,list): value=value[0] if len(value)==1 else None
    if not isinstance(value,str): return ''
    try:
        # Match the page's UTC-component display, without asserting that the
        # underlying index's Z suffix establishes the actual bid's time zone.
        return datetime.fromisoformat(value.replace('Z','+00:00')).strftime('%d-%m-%Y %H:%M:%S')
    except ValueError: return ''


def items(docs):
    output=[]
    for record in docs:
        bid=one(record.get('b_bid_number'))
        identifier=str(one(record.get('b_id','')))
        if not isinstance(bid,str) or not re.fullmatch(r'GEM/\d{4}/[BR]/\d+',bid) or not identifier.isdigit(): continue
        kind=number(record.get('b_bid_type'))
        path={2:'showradocumentPdf',5:'showdirectradocumentPdf'}.get(kind,'showbidDocument')
        if kind==2 and number(record.get('b_eval_type'))>0: path=None  # This route is an HTML auction schedule, not a PDF.
        ministry=str(one(record.get('ba_official_details_minName')) or '')
        department=str(one(record.get('ba_official_details_deptName')) or '')
        authority=registry_text(ministry+' '+department)
        # A West Bengal government buyer is relevant, but does not establish the
        # district where the work will happen. That remains unspecified.
        wb=bool(re.search(r'\bwest\s+bengal\b',authority,re.I))
        categories=record.get('b_category_name') or []
        if isinstance(categories,str): categories=[categories]
        title=one(record.get('bbt_title')) or (categories[0] if categories else '')
        output.append({'portal_tender_id':bid,'reference':bid,'title':str(title),'authority':authority,
                       'state':'West Bengal' if wb else '', 'location':'',
                       'scope_basis':'west_bengal_purchasing_authority' if wb else 'keyword_match_only',
                       'work_location_verified':False,
                       'opens':date_text(record.get('final_start_date_sort')),
                       'closes':date_text(record.get('final_end_date_sort')),
                       'portal_start_raw':record.get('final_start_date_sort'),
                       'portal_end_raw':record.get('final_end_date_sort'),
                       'public_document_url':'https://bidplus.gem.gov.in/'+path+'/'+identifier if path else '',
                       'notice_type':'Cancellation notice' if number(record.get('b_status')) in (3,5) else 'Tender notice',
                       'bid_kind':'reverse_auction' if kind in (2,5) else 'bid'})
    return output


def one(value):
    return value[0] if isinstance(value,list) and len(value)==1 else None if isinstance(value,list) else value


def number(value):
    try: return int(one(value))
    except (ValueError,TypeError): return 0


def registry_text(text):
    return ' '.join(text.replace('_',' ').split())


def payload(page):
    return {'page':page,'param':{'searchBid':'West Bengal','searchType':'fullText'},
            'filter':{'bidStatusType':'ongoing_bids','byType':'all','highBidValue':'',
                      'byEndDate':{'from':'','to':''},'sort':'Bid-End-Date-Oldest'}}


def response(client, page, token):
    client.validate(ENDPOINT);client.check_policy(ENDPOINT);client.throttle()
    data=urlencode({'payload':json.dumps(payload(page)),'csrf_bd_gem_nk':token}).encode()
    try:
        with client.open(ENDPOINT,data=data,headers={'Content-Type':'application/x-www-form-urlencoded',
                         'Referer':ROOT,'Origin':'https://bidplus.gem.gov.in'}) as reply:
            body=reply.read(source_fetch.MAX_BYTES+1)
            if len(body)>source_fetch.MAX_BYTES: raise source_fetch.AccessError('response_too_large','GeM response exceeds the listing limit')
            if requires_human_verification(body,reply.headers): raise source_fetch.AccessError('human_verification','GeM search requires administrator verification')
    except HTTPError as error:
        # Never include a response body, CSRF value or cookie in diagnostics.
        with error: body=error.read(65536)
        if requires_human_verification(body,error.headers): raise source_fetch.AccessError('human_verification','GeM search requires administrator verification') from None
        raise source_fetch.AccessError('http_error','GeM search returned HTTP '+str(error.code)) from None
    try: result=json.loads(body)
    except (ValueError,UnicodeDecodeError): raise source_fetch.AccessError('connector_required','GeM did not return a valid public bid-search JSON response') from None
    if not isinstance(result,dict): raise source_fetch.AccessError('connector_required','GeM search response schema changed')
    if str(result.get('code'))!='200': raise source_fetch.AccessError('connector_required','GeM search contract returned an unsuccessful result')
    try: result=result['response']['response']
    except (KeyError,TypeError): raise source_fetch.AccessError('connector_required','GeM search response schema changed') from None
    if (not isinstance(result.get('docs'),list) or not all(isinstance(doc,dict) for doc in result['docs'])
            or type(result.get('numFound')) is not int or result['numFound']<0
            or result.get('start')!=(page-1)*10):
        raise source_fetch.AccessError('connector_required','GeM search response schema changed')
    return result


def collect(*,client=None,max_pages=5,time_budget=240):
    client=client or source_fetch.Client(ROOT)
    content,_,_=client.get(ROOT)
    token=re.search(rb'''["']csrf_bd_gem_nk["']\s*:\s*["']([a-zA-Z0-9_-]{16,128})["']''',content)
    if not token: raise source_fetch.AccessError('connector_required','GeM public search CSRF field changed; connector review is needed')
    token=token[1].decode()
    with catalog.connect() as db:
        progress=db.execute('SELECT next_page,total_pages FROM portal_progress WHERE source_id=?',(SOURCE,)).fetchone()
    page=progress[0] if progress else 1
    total_pages=progress[1] if progress else 1
    stats={'state':'partial','pages':0,'imported':0,'review_required':0,'out_of_scope':0,'candidates':0}
    until=time.monotonic()+time_budget
    last_signature=None
    for _ in range(max_pages):
        if time.monotonic()>=until: break
        result=response(client,page,token)
        total_pages=max(1,math.ceil(result['numFound']/10))
        docs=result['docs']
        # An index can shrink between passes. Restart safely on the next pass.
        if page>total_pages:
            page=1
            with catalog.connect() as db:
                db.execute('INSERT OR REPLACE INTO portal_progress VALUES (?,?,?,?)',(SOURCE,page,total_pages,time.time()))
            break
        if result['numFound'] and not docs:
            raise source_fetch.AccessError('connector_required','GeM returned an empty page before the reported result set ended')
        signature=tuple(str(record.get('b_id')) for record in docs)
        if signature and signature==last_signature:
            raise source_fetch.AccessError('connector_required','GeM repeated a results page; pagination paused for review')
        last_signature=signature
        admitted=portals.admit(SOURCE,items(docs),json.dumps(docs).encode(),ROOT,method='gem_public_feed')
        for field in ('imported','review_required','out_of_scope'):stats[field]+=admitted[field]
        stats['candidates']+=len(docs);stats['pages']+=1
        page=page+1 if page<total_pages and docs else 1
        with catalog.connect() as db:
            db.execute('INSERT OR REPLACE INTO portal_progress VALUES (?,?,?,?)',(SOURCE,page,total_pages,time.time()))
        if page==1: break
    stats['detail']='Public GeM West Bengal keyword search; next page '+str(page)+'. Ambiguous locations require review; statewide coverage is unverified.'
    stats['pending_pages']=max(0,total_pages-page+1) if page>1 else 0
    if page>1: stats['continue_after']=30
    return stats
