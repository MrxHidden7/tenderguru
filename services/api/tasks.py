"""Celery execution bridge over the durable outbox. Run one Beat and bounded workers."""
import hashlib
import json
import os
import shutil
import time
from urllib.parse import urlsplit

from celery import Celery
from celery.signals import worker_ready
import redis

from . import catalog, documents, engine, registry, source_fetch

app = Celery('tenderguru', broker=os.environ.get('TENDERGURU_REDIS_URL', 'redis://redis:6379/0'))
app.conf.update(task_serializer='json', accept_content=['json'], result_serializer='json',
                timezone='Asia/Kolkata', enable_utc=True, task_acks_late=True,
                task_reject_on_worker_lost=True, worker_prefetch_multiplier=1,
                broker_connection_retry_on_startup=True,
                broker_transport_options={'visibility_timeout': 900, 'priority_steps': [0, 3, 6, 9], 'queue_order_strategy': 'priority'},
                task_soft_time_limit=480, task_time_limit=540,
                task_ignore_result=True, worker_max_tasks_per_child=30,
                beat_schedule={
                    **{name: {'task': 'tenderguru.schedule', 'schedule': seconds, 'args': [name],
                              'options': {'expires': seconds}} for name, seconds in engine.INTERVALS.items()},
                    'outbox': {'task': 'tenderguru.publish', 'schedule': 30.0, 'options': {'expires': 30}},
                })


@worker_ready.connect
def start_collection(**kwargs):
    catalog.initialize()
    engine.snapshot('worker', {'process': os.getpid(), 'state': 'ready'})
    if os.environ.get('TENDERGURU_STARTUP_SYNC', '1') == '1':
        from .primary_portals import activate_public_collectors
        activate_public_collectors()
        for kind in ('sources', 'documents', 'health'):
            engine.enqueue(kind)
        publish.delay()


def connection():
    return redis.Redis.from_url(app.conf.broker_url, socket_timeout=5, socket_connect_timeout=5)


@app.task(name='tenderguru.schedule')
def schedule(kind):
    catalog.initialize()
    engine.enqueue(kind)
    publish()


@app.task(name='tenderguru.publish')
def publish():
    catalog.initialize()
    engine.recover()
    engine.snapshot('scheduler', {'process': os.getpid(), 'outbox': 'publishing'})
    now = time.time()
    with catalog.connect() as db:
        rows = db.execute("SELECT id,kind,source_id FROM engine_jobs WHERE state='queued' AND available<=? AND "
                          "(published IS NULL OR published<?) ORDER BY CASE WHEN kind='document' THEN 1 ELSE 0 END,available LIMIT 100", (now, now - 120)).fetchall()
    priorities = document_priorities() if any(row[1] == 'document' for row in rows) else {}
    for job_id, kind, source_id in rows:
        from .primary_portals import PORTALS, canonical
        priority = priorities.get(source_id,6) if kind=='document' else 3 if kind=='source' and canonical(source_id) not in PORTALS else 0
        execute.apply_async(args=[job_id], task_id=job_id, priority=priority)
        with catalog.connect() as db:
            db.execute('UPDATE engine_jobs SET published=? WHERE id=?', (now, job_id))
    return len(rows)


def source_job(source_id):
    source = engine.source(source_id)
    wait = engine.source_wait(source_id)
    if wait is None:
        return {'state': 'human_verification', 'detail': 'Source is awaiting verification review'}
    if wait:
        return {'state': 'deferred', 'delay': wait, 'detail': 'Waiting for the source polling interval or error backoff'}
    profile = engine.profile(source_id)
    from . import primary_portals, portal_worker
    if primary_portals.canonical(source_id) in primary_portals.PORTALS:
        result = portal_worker.collect(primary_portals.canonical(source_id))
        source_fetch.save_status(source_id, source_fetch.stamp(), result['state'], result.get('detail',''),
                                 result.get('pages',0), result.get('imported',0), result.get('candidates',0),
                                 pending_pages=result.get('pending_pages',0))
    else:
        from .browser_capture import HybridClient
        client = HybridClient(source, profile) if source_fetch.seeds(source) else None
        result = source_fetch.collect(source, client=client, time_budget=300,
                                      unvisited_only=not engine.eligible(source_id))
    if source.get('district'):
        with catalog.connect() as db:
            db.execute('INSERT INTO source_runs(district,checked_at,records,error) VALUES (?,?,?,?)',
                       (source['district'], result.get('checked_at', source_fetch.stamp()), result.get('imported', 0),
                        result.get('detail') if result.get('state') not in {'collecting','collected','partial','extraction_required','connector_required'} else None))
    engine.record_source(source_id, result)
    if result['state'] in {'fetch_error', 'http_error', 'robots_unavailable', 'browser_error'}:
        raise RuntimeError(result.get('detail', result['state']))
    return result


def document_priorities():
    priorities = {}
    with catalog.connect() as db:
        for (data,) in db.execute('SELECT data FROM tenders'):
            tender = catalog.decorate(json.loads(data))
            priority = 3 if tender['status'] in {'Open', 'Upcoming', 'Corrigendum'} else 9
            for url in tender.get('documents', [tender['document']]):
                priorities[url] = min(priority, priorities.get(url, 9))
    return priorities


def document_urls():
    priorities = document_priorities()
    with catalog.connect() as db:
        urls = {row[0] for row in db.execute('SELECT DISTINCT document_url FROM collection_intake')} | priorities.keys()
    return sorted((url for url in urls if source_fetch.allowed_url(url, source_fetch.document_hosts())),
                  key=lambda url: (priorities.get(url, 6), url))


def work(job):
    kind = job['kind']
    if kind == 'source': return source_job(job['source_id'])
    if kind == 'document': return documents.synchronize(job['source_id'])
    if kind in {'sources', 'corrigenda'}:
        selected = registry.SOURCES
        # A new corrigendum can appear on a source with no previous indexed
        # corrigenda. Check all eligible publishers, honoring source circuits.
        count = 0
        with catalog.connect() as db:
            held = {row[0] for row in db.execute("SELECT source_id FROM engine_verifications WHERE state='awaiting_review'")}
        for source in selected:
            from .primary_portals import ALIASES
            if source['id'] in ALIASES: continue
            if (source.get('connector_status') != 'disabled' and not source.get('access_state')
                    and source.get('source_group') not in ('Local government directories', 'Supporting and discovery references')
                    and source_fetch.seeds(source) and source['id'] not in held):
                engine.enqueue('source', source['id']); count += 1
        return {'queued_sources': count}
    if kind == 'documents':
        urls = document_urls()
        for url in urls: engine.enqueue('document', url)
        from . import ai, docread
        with catalog.connect() as db:
            automatic = ai.settings(db)['auto_read']
        reading = docread.run(docread.AUTO_LIMIT) if automatic else {'state': 'disabled_by_operator'}
        return {'queued_documents': len(urls), 'ai_document_reading': reading}
    if kind == 'closed':
        with catalog.connect() as db:
            rows = [catalog.decorate(json.loads(row[0])) for row in db.execute('SELECT data FROM tenders')]
        result = {state: sum(row['status'] == state for row in rows) for state in ('Open','Closed','Corrigendum','Cancellation notice','Award notice')}
        engine.snapshot('closed', result)
        return result
    if kind == 'health':
        from . import monitor
        result = {'problems': monitor.check(), 'load_average': os.getloadavg(),
                  'disk': shutil.disk_usage(os.path.dirname(os.environ.get('TENDERGURU_DB', '/data/tenderguru.sqlite3')))._asdict()}
        engine.snapshot('health', result)
        return result
    if kind == 'awards':
        from .award_extract import run
        result = run()
        engine.snapshot('awards', result)
        return result
    if kind == 'backup':
        from . import backup
        path, counts = backup.create()
        result = {'file': path.name, 'tables': counts}
        engine.snapshot('backup', result)
        return result
    raise ValueError('Unknown scheduled job')


@app.task(name='tenderguru.execute')
def execute(job_id):
    catalog.initialize()
    engine.snapshot('worker', {'process': os.getpid(), 'job': job_id})
    job = engine.claim(job_id)
    if job is None: return {'state': 'already_claimed'}
    source = engine.source(job['source_id']) if job['kind'] == 'source' else None
    urls = source_fetch.seeds(source) if source else [job['source_id']] if job['kind'] == 'document' else []
    host = urlsplit(urls[0]).hostname if urls else job['kind']
    lock = connection().lock('tenderguru:host:' + hashlib.sha256(str(host).encode()).hexdigest(),
                              timeout=engine.LEASE_SECONDS, blocking_timeout=0)
    acquired = False
    try:
        acquired = lock.acquire(blocking=False)
        if not acquired:
            engine.defer(job)
            return {'state': 'deferred'}
        result = work(job)
        if result.get('state') == 'deferred':
            engine.defer(job, result.get('delay', 30), result.get('detail', 'Waiting for source polling interval'))
            return result
        if job['kind']=='source' and result.get('continue_after') and engine.source_wait(job['source_id'])==0:
            engine.defer(job,result['continue_after'],'Continuing primary portal pagination')
            return result
        from .primary_portals import PORTALS, canonical
        if job['kind'] == 'source' and canonical(job['source_id']) not in PORTALS and engine.source_wait(job['source_id']) == 0:
            # Keep the same durable job until newly discovered pages are visited;
            # continuation does not consume the transient-error retry budget.
            with catalog.connect() as db:
                pending = db.execute('SELECT 1 FROM collection_frontier WHERE source_id=? AND checked_at IS NULL LIMIT 1',
                                     (job['source_id'],)).fetchone()
            if pending:
                engine.defer(job, 30, 'Continuing unvisited source pages')
                return result
        held = result.get('state') in {'human_verification', 'authorised_feed_required', 'compromised_domain'}
        engine.finish(job, 'blocked' if held else 'succeeded', json.dumps(result, default=str))
        return result
    except Exception as error:
        engine.finish(job, 'failed', type(error).__name__ + ': ' + str(error))
        raise
    finally:
        if acquired:
            try: lock.release()
            except redis.exceptions.LockError: pass
