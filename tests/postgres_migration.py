"""Real PostgreSQL migration acceptance; uses disposable databases only."""
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import uuid
from unittest import mock

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.api import catalog, database, migrate_postgres


def run():
    root_url = os.environ['TEST_POSTGRES_URL']
    name = 'tg_migration_' + uuid.uuid4().hex[:12]
    config = conninfo_to_dict(root_url)
    config['dbname'] = name
    # API configuration accepts PostgreSQL URLs; use libpq URI encoding.
    from urllib.parse import quote
    url = 'postgresql://' + quote(config['user'], safe='') + ':' + quote(config['password'], safe='') + '@' + config['host'] + ':' + config['port'] + '/' + name
    with psycopg.connect(root_url, autocommit=True) as admin:
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    try:
        with tempfile.TemporaryDirectory() as folder:
            source = str(Path(folder) / 'source.db')
            with mock.patch.dict(os.environ, {'TENDERGURU_DATABASE_URL': '', 'TENDERGURU_DB': source}):
                catalog.initialize()
                with catalog.connect() as db:
                    db.execute('INSERT INTO users VALUES (?,?,?)', (87, 'migrate@example.test', 'hash'))
                    db.execute('INSERT INTO vault_docs(user_id,name,mime,size,sha256,pages,searchable,data,created_at) VALUES (?,?,?,?,?,?,?,?,?)',
                               (87, 'proof.pdf', 'application/pdf', 3, 'hash', '[]', 0, b'\x00\x01\xff', '2026-12-10'))
            before = Path(source).read_bytes()
            with mock.patch.dict(os.environ, {'TENDERGURU_DATABASE_URL': url}):
                with sqlite3.connect(source) as broken:
                    original = broken.execute('SELECT id,data FROM tenders LIMIT 1').fetchone()
                    broken.execute('UPDATE tenders SET data=? WHERE id=?', ('invalid-json', original[0]))
                try:
                    migrate_postgres.migrate(source)
                    raise AssertionError('Invalid JSON must abort migration')
                except sqlite3.OperationalError:
                    pass
                with psycopg.connect(url) as check:
                    assert not check.execute("SELECT 1 FROM information_schema.tables WHERE table_schema='public'").fetchone()
                with sqlite3.connect(source) as repaired:
                    repaired.execute('UPDATE tenders SET data=? WHERE id=?', (original[1], original[0]))
                before = Path(source).read_bytes()
                report = migrate_postgres.migrate(source)
                assert report['users']['rows'] == 1
                assert Path(source).read_bytes() == before
                with catalog.connect() as db:
                    assert db.execute('SELECT data FROM vault_docs').fetchone()[0] == b'\x00\x01\xff'
                    new = db.execute('INSERT INTO users(email,password) VALUES (?,?)', ('new@example.test', 'hash')).lastrowid
                    assert new > 87
                try:
                    migrate_postgres.migrate(source)
                    raise AssertionError('Migration must refuse a nonempty destination')
                except ValueError as error:
                    assert 'empty' in str(error)
                print('Migration: all table hashes match, binary files survive, identity sequence advanced, existing destination refused')
    finally:
        with psycopg.connect(root_url, autocommit=True) as admin:
            admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))


if __name__ == '__main__':
    run()
