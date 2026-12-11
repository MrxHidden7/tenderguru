"""Container smoke: both real browsers and a Redis-brokered Celery job, using only local fixtures."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest import mock

from services.api import browser_capture, catalog, engine, registry, source_fetch

with tempfile.TemporaryDirectory() as folder:
    os.environ['TENDERGURU_STARTUP_SYNC'] = '0'
    os.environ['TENDERGURU_DB'] = str(Path(folder) / 'runtime.sqlite3')
    catalog.initialize()
    source = next(row for row in registry.SOURCES if source_fetch.seeds(row) and not row.get('access_state'))
    fixture = 'data:text/html,<input id="q"><button id="filter" onclick="document.getElementById(\'result\').textContent=\'Rendered tender \'+document.getElementById(\'q\').value">Filter</button><div id="result"></div>'
    profile = {'actions': [{'kind': 'fill', 'selector': '#q', 'value': 'Bankura'},
                           {'kind': 'click', 'selector': '#filter'}]}
    for mode in ('playwright', 'seleniumbase'):
        with mock.patch.object(source_fetch.Client, 'validate'), mock.patch.object(source_fetch.Client, 'check_policy'):
            content, _, _ = browser_capture.capture(source['id'], fixture, mode, profile, session_root=folder + '/sessions')
        assert b'Rendered tender Bankura' in content, mode
        print(mode + ': rendered JavaScript and completed local filter actions', flush=True)

    from services.api import tasks
    # Exercise the actual portal browser lifecycle against intercepted local
    # fixtures. No external request or CAPTCHA submission is made by this test.
    from services.api import portal_worker, primary_portals
    from playwright.sync_api import BrowserContext
    original_route = BrowserContext.route
    detail = '''<html><body><button>Expand All</button>
    <div class="v-row"><div>Tender ID :</div><div>2026_TEST_12345_1</div></div>
    <div class="v-row"><div>Tender Title :</div><div>Synthetic Bankura road works</div></div>
    <table><tr><td>Published Date</td><td>11-Dec-2026 06:55 PM</td></tr>
    <tr><td>Bid Submission End Date</td><td>23-Dec-2026 06:55 PM</td></tr>
    <tr><td>Location</td><td>Bankura, West Bengal</td></tr></table>
    <a href="javascript:void(0)">Tendernotice_1.pdf</a></body></html>'''
    # Reproduce the real fixed-height, clipped, continuously animated panel.
    # The second row sits outside the panel until its presentation is expanded.
    home = '''<html><style>
    @keyframes scroll-up { from { transform:translateY(0); } to { transform:translateY(-500px); } }
    tbody { animation:scroll-up 8s linear infinite; }
    .v-table__wrapper, .scrolling-container { overflow:hidden; height:80px; }
    .scrolling-container[data-portal] { min-height:80px !important; max-height:80px !important; }
    .v-card-text { height:100px; }
    .v-card { height:140px; overflow:hidden; position:relative; }
    th { height:180px; }
    body.tour-active main { pointer-events:none; }
    .tour-card { position:fixed; top:10px; right:10px; background:white; }
    </style><body class="tour-active"><div class="layout-container"><main inert>
    <section id="home-table"><div class="v-card"><div class="v-card-text">
    <div style="max-height:80px;height:80px;overflow:hidden">
    <div class="scrolling-container" data-portal><div class="v-table__wrapper"><table><tbody>
    <tr><th scope="row" onclick="location.href='/detail'">First public tender</th></tr>
    <tr><th scope="row" onclick="location.href='/detail'">Synthetic Bankura road works</th></tr>
    </tbody></table></div></div></div></div></div></section>
    <section id="home-calendar" style="position:relative;height:600px;background:white">Calendar</section>
    </main></div>
    <script>
    setTimeout(() => {
        const card=document.createElement('div');card.className='tour-card';
        const close=document.createElement('button');
        close.innerHTML='<i class="dialog-close" aria-hidden="true">x</i>';
        close.onclick=() => {
            document.body.classList.remove('tour-active');
            document.querySelector('main').inert=false;card.remove();
        };
        card.append(close);document.body.append(card);
    },150);
    </script></body></html>'''
    def fixtures(context, pattern, handler):
        return original_route(context,pattern,lambda route: route.fulfill(status=200,content_type='text/html',
                body=detail if '/detail' in route.request.url else home))
    with mock.patch.object(BrowserContext,'route',fixtures), mock.patch.object(source_fetch.Client,'validate'), \
         mock.patch.object(source_fetch.Client,'check_policy'), mock.patch.dict(os.environ,{
             'TENDERGURU_BROWSER_SESSIONS':folder+'/portal-browser','TENDERGURU_PORTAL_DETAIL_LIMIT':'2'}):
        result = portal_worker.capture('wb-eprocurement')
        assert result['pages']==2 and result['imported']==2, result
        with catalog.connect() as db:
            row = db.execute("SELECT data FROM tenders WHERE id='wb-eprocurement-2026_TEST_12345_1'").fetchone()
        assert row and 'portal_only' in row[0]
        detail = detail.replace('</body>','<form><input name="captcha"></form></body>')
        try:
            portal_worker.capture('wb-eprocurement')
        except source_fetch.AccessError as error:
            assert error.state=='human_verification'
        else:
            raise AssertionError('Portal collector did not stop at a verification form')
    print('Portal browser: published metadata admitted, no PDF claim, verification form stops collection',flush=True)
    tasks.connection().ping()
    job = engine.enqueue('closed')
    urgent = engine.enqueue('awards')
    tasks.execute.apply_async(args=[job], task_id=job, priority=9)
    tasks.execute.apply_async(args=[urgent], task_id=urgent, priority=0)
    with catalog.connect() as db:
        db.execute('UPDATE engine_jobs SET published=? WHERE id IN (?,?)', (time.time(), job, urgent))
    worker = subprocess.Popen([sys.executable, '-m', 'celery', '-A', 'services.api.tasks:app',
                               'worker', '--pool=solo', '--concurrency=1', '--loglevel=WARNING'],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        tasks.publish()
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            with catalog.connect() as db:
                results = dict((identifier, (state, finished)) for identifier, state, finished in db.execute(
                    'SELECT id,state,finished FROM engine_jobs WHERE id IN (?,?)', (job, urgent)))
                state = results[job][0]
            if all(row[0] == 'succeeded' for row in results.values()): break
            time.sleep(.2)
        assert all(row[0] == 'succeeded' for row in results.values()), results
        assert results[urgent][1] <= results[job][1], 'Urgent job was held behind the archive queue'
        print('Redis/Celery: brokered jobs persisted; urgent work consumed ahead of an older low-priority job', flush=True)
    finally:
        worker.terminate()
        worker.wait(timeout=10)
