"""Run existing application workflows against a real disposable PostgreSQL server.

TEST_POSTGRES_URL must point to a test-only database whose owner can create and
drop schemas. Every SQLite test fixture path maps to a private schema, leaving
public untouched. Never set this to a production database.
"""
import hashlib
import os
from pathlib import Path
import sys
import unittest
from unittest import mock
import uuid

import psycopg
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.api import database


def run():
    url = os.environ['TEST_POSTGRES_URL']
    prefix = 'tg_test_' + uuid.uuid4().hex[:10] + '_'
    schemas = set()

    def connection(path):
        schema = prefix + hashlib.sha256(str(path).encode()).hexdigest()[:20]
        if schema not in schemas:
            with psycopg.connect(url, autocommit=True) as admin:
                admin.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
            schemas.add(schema)
        db = database.PostgresConnection(url)
        db.raw.execute(sql.SQL('SET search_path TO {}').format(sql.Identifier(schema)))
        db.raw.commit()
        return db

    try:
        with mock.patch.dict(os.environ, {'TENDERGURU_DATABASE_URL': url}), mock.patch.object(database, 'connect', connection):
            suite = unittest.TestSuite()
            for name in ('test_tenderguru', 'test_accounts', 'test_ai', 'test_ai_admin', 'test_aiextra',
                         'test_contractors_pipeline', 'test_notifications', 'test_stage16',
                         'test_docread', 'test_source_fetch', 'test_engine', 'test_collection_routes', 'test_source_scope', 'test_primary_portals', 'test_gem_connector'):
                path = Path(__file__).parent / (name + '.py')
                if not path.exists():
                    raise RuntimeError('Missing PostgreSQL acceptance module: ' + name)
                suite.addTests(unittest.defaultTestLoader.discover(str(path.parent), pattern=path.name))
            result = unittest.TextTestRunner(verbosity=2).run(suite)
            if not result.wasSuccessful():
                return 1
            from concurrent.futures import ThreadPoolExecutor
            from services.api import catalog, engine
            with mock.patch.dict(os.environ, {'TENDERGURU_DB': 'postgres-concurrency-fixture'}):
                catalog.initialize()
                job_id = engine.enqueue('closed')
                with ThreadPoolExecutor(max_workers=8) as workers:
                    claims = list(workers.map(lambda _: engine.claim(job_id), range(8)))
                assert sum(row is not None for row in claims) == 1
                try:
                    with catalog.connect() as db:
                        db.execute('INSERT INTO users(email,password) VALUES (?,?)', ('rollback@example.test', 'hash'))
                        raise RuntimeError('intentional rollback')
                except RuntimeError:
                    pass
                with catalog.connect() as db:
                    assert not db.execute('SELECT 1 FROM users WHERE email=?', ('rollback@example.test',)).fetchone()
                    uid = db.execute('INSERT INTO users(email,password) VALUES (?,?)', ('parent@example.test', 'hash')).lastrowid
                    db.execute('INSERT INTO sessions VALUES (?,?,?)', ('persist-parent', uid, 9999999999))
                    db.execute('INSERT OR REPLACE INTO users VALUES (?,?,?)', (uid, 'updated@example.test', 'hash'))
                    assert db.execute('SELECT user_id FROM sessions WHERE digest=?', ('persist-parent',)).fetchone()[0] == uid
                print('PostgreSQL: 8 competing claims yield one owner; rollback and parent-preserving upserts passed')
            return 0
    finally:
        with psycopg.connect(url, autocommit=True) as admin:
            for schema in sorted(schemas):
                admin.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))


if __name__ == '__main__':
    raise SystemExit(run())
