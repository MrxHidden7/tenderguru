"""Portal-specific metadata admission. CAPTCHA forms are never submitted.

Public latest-page collection is deliberately partial. Operator captures can add
verified search/detail pages without pretending they establish unattended access.
"""
import hashlib
import json
import re
import time
from datetime import datetime
from urllib.parse import urljoin, urlsplit

from lxml import html

from . import catalog, registry, source_fetch
from .import_bankura import store_rows

PORTALS = {
    'wb-eprocurement': {'name': 'WB Tenders', 'url': 'https://wbtenders.gov.in/', 'state': 'West Bengal', 'public_latest': True},
    'cppp': {'name': 'CPPP eProcurement', 'url': 'https://eprocure.gov.in/nggepnic/', 'state': None, 'public_latest': True},
    'gem-bidplus': {'name': 'GeM Public Bids', 'url': 'https://bidplus.gem.gov.in/all-bids', 'state': None, 'public_latest': False, 'public_search':True},
}
ALIASES = {'scope-0-3-0-0': 'gem-bidplus', 'scope-0-4-0-0': 'cppp'}
UNKNOWN_DISTRICT = 'District not specified'
FIELDS = {
    'Tender ID': 'portal_tender_id', 'Bid Number': 'portal_tender_id', 'Bid No': 'portal_tender_id',
    'Tender Reference Number': 'reference', 'Tender Title': 'title', 'Title': 'title',
    'Organisation Chain': 'authority', 'Published Date': 'opens', 'Start Date': 'opens',
    'Bid Submission End Date': 'closes', 'End Date': 'closes', 'Closing Date': 'closes',
    'Location': 'location', 'Consignee State': 'state', 'State': 'state',
    'Tender Value in ₹': 'official', 'EMD Amount in ₹': 'emd',
}
LOOKUP = {registry.normalize(label): key for label, key in FIELDS.items()}


def canonical(source_id):
    return ALIASES.get(source_id, source_id)


def activate_public_collectors():
    """One-time scope transition, called only by the new worker after rollout.

    Preserve old review reasons as evidence. New verification failures still
    create holds; restarting a worker never repeatedly releases those holds.
    """
    activated=[]
    with catalog.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        for key,config in PORTALS.items():
            marker='public-portal-v1:'+key
            if db.execute('SELECT 1 FROM engine_snapshots WHERE kind=?',(marker,)).fetchone(): continue
            previous=db.execute('SELECT state,reason FROM engine_verifications WHERE source_id=?',(key,)).fetchone()
            db.execute("UPDATE engine_verifications SET state='superseded_collector_scope' WHERE source_id=? AND state='awaiting_review'",(key,))
            db.execute('UPDATE engine_circuits SET failures=0,next_allowed=0 WHERE source_id=?',(key,))
            db.execute("UPDATE engine_jobs SET available=0,published=NULL WHERE source_id=? AND kind='source' AND state='queued'",(key,))
            db.execute('INSERT INTO engine_snapshots VALUES (?,?,?)',(marker,json.dumps({'public_url':config['url'],
                       'previous_review':list(previous) if previous else None,
                       'note':'Public collector scope changed; full search/document verification is not cleared'}),time.time()))
            activated.append(key)
    for key in activated: engine_enqueue(key)
    return activated


def engine_enqueue(key):
    from . import engine
    return engine.enqueue('source',key,manual=True)


def initialize(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS portal_captures (
        id TEXT PRIMARY KEY, source_id TEXT NOT NULL, source_url TEXT NOT NULL,
        captured TEXT NOT NULL, actor INTEGER, method TEXT NOT NULL, state TEXT NOT NULL,
        data TEXT NOT NULL, detail TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS portal_progress (source_id TEXT PRIMARY KEY, next_page INTEGER NOT NULL,
            total_pages INTEGER NOT NULL, updated REAL NOT NULL);''')


def stamp_date(value):
    for fmt in ('%d-%b-%Y %I:%M %p','%d-%m-%Y %H:%M:%S','%Y-%m-%d %H:%M:%S',
                '%d-%m-%Y %H:%M','%d/%m/%Y %H:%M','%d-%m-%Y %I:%M %p',
                '%d/%m/%Y %I:%M %p','%d-%b-%Y','%Y-%m-%d'):
        try:
            return datetime.strptime(value.strip(), fmt).isoformat(timespec='seconds')
        except ValueError:
            pass
    return None


def validate_url(source_id, url):
    key = canonical(source_id)
    if key not in PORTALS:
        raise ValueError('Unsupported primary portal')
    parts, expected = urlsplit(url), urlsplit(PORTALS[key]['url'])
    if (parts.scheme != 'https' or parts.hostname != expected.hostname or parts.username or parts.password
            or parts.port not in (None,443)):
        raise ValueError('Capture URL must belong to the selected official portal')
    return key


def fields(tree):
    output = {}
    # GePNIC detail tables contain alternating labels and values; header facts
    # use Vuetify label/value columns instead of table cells.
    for tr in tree.xpath('//tr'):
        cells = tr.xpath('./td | ./th')
        for i in range(len(cells)-1):
            label = registry.normalize(cells[i].text_content().rstrip(' :'))
            if label in LOOKUP:
                output[LOOKUP[label]] = ' '.join(cells[i+1].text_content().split())
    for row in tree.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," v-row ")]'):
        cells = row.xpath('./div')
        if len(cells) == 2:
            label = registry.normalize(cells[0].text_content().rstrip(' :'))
            if label in LOOKUP:
                output[LOOKUP[label]] = ' '.join(cells[1].text_content().split())
    return output


def listing_items(tree):
    """Recognize rendered search-result tables by their visible column labels."""
    for table in tree.xpath('//table'):
        headings = table.xpath('.//tr[th][1]/th')
        labels = [registry.normalize(c.text_content()) for c in headings]
        def column(*names):
            return next((i for i, label in enumerate(labels) if label in names), None)
        start = column('e published date','e publish date','published date','start date')
        end = column('bid submission closing date','closing date','end date')
        title = column('title and ref no tender id','tender title','title')
        if any(i is None for i in (start,end,title)):
            continue
        for tr in table.xpath('.//tr[td]'):
            cells = tr.xpath('./td')
            if len(cells) != len(labels): continue
            text = ' '.join(cells[title].text_content().split())
            identifier = re.search(r'\b\d{4}_[A-Z][A-Z0-9]*_\d+_\d+\b|\bGEM/\d{4}/B/\d+\b',text)
            if not identifier: continue
            yield {'portal_tender_id':identifier[0], 'title':text, 'reference':identifier[0],
                   'opens':' '.join(cells[start].text_content().split()),
                   'closes':' '.join(cells[end].text_content().split()),
                   'location': next((' '.join(cells[i].text_content().split()) for i,l in enumerate(labels) if l=='location'),'')}


def parse_capture(source_id, content, source_url, *, actor=None, method='operator_capture', notice_type='Tender notice'):
    key = validate_url(source_id, source_url)
    if len(content) > 8_000_000: raise ValueError('Capture exceeds 8 MB')
    tree = html.fromstring(content)
    detail = fields(tree)
    items = [detail] if detail.get('portal_tender_id') else list(listing_items(tree))
    if key=='gem-bidplus' and not items:
        from .gem_connector import captured_items
        items=captured_items(content)
    if not items:
        raise ValueError('No supported rendered tender detail or search rows found. Save the fully loaded page, not its JavaScript shell.')
    return admit(key, items, content, source_url, actor=actor, method=method, notice_type=notice_type)


def admit(key, items, content, source_url, *, actor=None, method='operator_capture', notice_type='Tender notice'):
    validate_url(key,source_url)
    result = {'imported':0,'review_required':0,'out_of_scope':0}
    for item in items[:2000]:
        identifier = item.get('portal_tender_id','').strip()
        if not re.fullmatch(r'\d{4}_[A-Z][A-Z0-9]*_\d+_\d+|GEM/\d{4}/[BR]/\d+',identifier):
            result['review_required'] += 1; continue
        start,end = stamp_date(item.get('opens','')),stamp_date(item.get('closes',''))
        location = item.get('location','')
        districts = registry.find_districts(location)
        state = PORTALS[key]['state'] or item.get('state','')
        wb = registry.normalize(state) == 'west bengal' or bool(re.search(r'\bwest\s+bengal\b',location,re.I))
        state = 'imported' if wb and start and end and start<=end and item.get('title') else 'review_required'
        if not wb and location and re.search(r'\b(?:Delhi|Maharashtra|Karnataka|Kerala|Tamil Nadu|Uttar Pradesh|Uttarakhand|Rajasthan)\b',location,re.I):
            state='out_of_scope'
        suffix = '-corrigendum' if notice_type=='Corrigendum' else ''
        tender_id = key + '-' + identifier.replace('/','-') + suffix
        capture_id = hashlib.sha256((key+'\n'+identifier+suffix+'\n'+hashlib.sha256(content).hexdigest()).encode()).hexdigest()
        document_url=item.get('public_document_url','')
        if key!='gem-bidplus' or not re.fullmatch(r'https://bidplus\.gem\.gov\.in/(?:showbidDocument|showradocumentPdf|showdirectradocumentPdf)/\d+',document_url):
            document_url=''
        row = dict(item, id=tender_id, portal=key, state='West Bengal' if wb else None,
                   district=districts[0] if len(districts)==1 else UNKNOWN_DISTRICT,
                   source=PORTALS[key]['url'], source_id=key, authority=item.get('authority') or PORTALS[key]['name'],
                   document=document_url or PORTALS[key]['url'], documents=[document_url] if document_url else [],
                   document_access='public_link' if document_url else 'portal_only',
                   notice_type=item.get('notice_type',notice_type), department='Unclassified', checked=catalog.today().isoformat(),
                   metadata_basis={'method':method,'capture':capture_id},
                   deadline_precision='minute' if re.search(r'\d{1,2}:\d{2}',item.get('closes','')) else 'day')
        if start: row['opens']=start[:10]
        if end: row['closes']=end[:10]
        if key!='gem-bidplus':
            if start: row['published_at']=start+'+05:30'
            if end: row['closes_at']=end+'+05:30'
        else:
            row['deadline_precision']='day'
            row['deadline_timezone']='unconfirmed; original portal date fields retained'
        for money in ('official','emd'):
            value=re.sub(r'[,₹\s]','',str(row.get(money,'')))
            if re.fullmatch(r'\d+(?:\.\d{1,2})?',value): row[money]=value
            else: row.pop(money,None)
        explanation = ('Source-backed metadata; documents must be opened on the official portal' if state=='imported' else
                       'Requires explicit West Bengal work location, publication/closing dates and title')
        with catalog.connect() as db:
            db.execute('INSERT OR IGNORE INTO portal_captures VALUES (?,?,?,?,?,?,?,?,?)',
                       (capture_id,key,source_url,source_fetch.stamp(),actor,method,state,json.dumps(row),explanation))
            if state=='imported': store_rows(db,[row])
            if document_url and state!='out_of_scope':
                evidence='GeM public bid result; '+('West Bengal purchasing authority' if wb else 'West Bengal keyword match, work location unverified')
                intake_id=hashlib.sha256((key+'\n'+document_url).encode()).hexdigest()
                db.execute('INSERT INTO collection_intake VALUES (?,?,?,?,?,?,?,?,?) '
                           'ON CONFLICT(id) DO UPDATE SET last_seen=excluded.last_seen,title=excluded.title',
                           (intake_id,key,document_url,source_url,item.get('title',identifier),evidence,
                            source_fetch.stamp(),source_fetch.stamp(),'imported' if state=='imported' else 'extraction_required'))
        result[state] += 1
    return result


def overview():
    with catalog.connect() as db:
        counts = {(source,state):count for source,state,count in db.execute('SELECT source_id,state,COUNT(*) FROM portal_captures GROUP BY source_id,state')}
        latest = {source:captured for source,captured in db.execute('SELECT source_id,MAX(captured) FROM portal_captures GROUP BY source_id')}
        live = {source:captured for source,captured in db.execute("SELECT source_id,MAX(captured) FROM portal_captures WHERE method IN ('public_latest_browser','gem_public_feed') GROUP BY source_id")}
        progress = {source:{'next_page':page,'total_pages':pages} for source,page,pages in db.execute('SELECT source_id,next_page,total_pages FROM portal_progress')}
    return [{'id':key, **data, 'coverage_complete':False, 'last_capture':latest.get(key),
             'live_verified':key in live,
             'pagination':progress.get(key),
             'captures':{state:counts.get((key,state),0) for state in ('imported','review_required','out_of_scope')},
             'access':('Public latest-page metadata only; full search and PDF access may require verification' if key in live else
                       'Public latest-page collector awaiting backend live acceptance; full search and PDF access may require verification') if data['public_latest'] else
                      ('Public bid-search collector configured; live acceptance pending' if key not in live else
                       'Public West Bengal keyword search collected; ambiguous locations remain in review')} for key,data in PORTALS.items()]
