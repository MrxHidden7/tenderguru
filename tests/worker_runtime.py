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
