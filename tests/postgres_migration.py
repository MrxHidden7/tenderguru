"""Real PostgreSQL migration acceptance; uses disposable databases only."""
import os
import json
import hashlib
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
from services.api import catalog, database, migrate_postgres, postgres_backup


def run():
    root_url = os.environ['TEST_POSTGRES_URL']
    name = 'tg_migration_' + uuid.uuid4().hex[:12]
    config = conninfo_to_dict(root_url)
    config['dbname'] = name
    # API configuration accepts PostgreSQL URLs; use libpq URI encoding.
    from urllib.parse import quote
    url = 'postgresql://' + quote(config['user'], safe='') + ':' + quote(config['password'], safe='') + '@' + config['host'] + ':' + config['port'] + '/' + name
    restored_name = name + '_restored'
    with psycopg.connect(root_url, autocommit=True) as admin:
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(restored_name)))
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
                    broken.execute('DROP INDEX tenders_document_lookup')
                    original = broken.execute('SELECT id,data FROM tenders LIMIT 1').fetchone()
                    broken.execute('UPDATE tenders SET data=? WHERE id=?', ('invalid-json', original[0]))
                try:
                    migrate_postgres.migrate(source)
                    raise AssertionError('Invalid JSON must abort migration')
                except (sqlite3.OperationalError, psycopg.Error):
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
                # Use the exact server-major client tools in a disposable Docker
                # container. This tests the application archive path end to end.
                native_tool = postgres_backup.tool
                def docker_tool(command):
                    prefix = ['docker', 'run', '--rm', '--network=host',
                              '--user=' + str(os.getuid()) + ':' + str(os.getgid()),
                              '-e', 'PGDATABASE', '-e', 'PGHOST', '-e', 'PGPORT',
                              '-e', 'PGUSER', '-e', 'PGPASSWORD',
                              '-v', folder + ':' + folder, 'postgres:17-alpine']
                    return native_tool(prefix + command)
                with mock.patch.object(postgres_backup, 'tool', docker_tool), mock.patch.dict(os.environ, {
                        'PGHOST': config['host'], 'PGPORT': config['port'],
                        'PGUSER': config['user'], 'PGPASSWORD': config['password']}):
                    archive, counts = postgres_backup.create(14, Path(folder) / 'backups')
                    manifest = json.loads(archive.with_suffix('.pgdump.json').read_text())
                    with archive.open('rb') as contents:
                        assert manifest['sha256'] == hashlib.file_digest(contents, 'sha256').hexdigest()
                    postgres_backup.tool(['pg_restore', '--single-transaction', '--no-owner', '--no-privileges',
                                          '--dbname=' + restored_name, str(archive)])
                restore_config = {**config, 'dbname': restored_name}
                with psycopg.connect(make_conninfo(**restore_config)) as restored:
                    for table, count in counts.items():
                        actual = restored.execute(sql.SQL('SELECT COUNT(*) FROM {}').format(sql.Identifier(table))).fetchone()[0]
                        assert actual == count, table
                    assert restored.execute('SELECT data FROM vault_docs').fetchone()[0] == b'\x00\x01\xff'
                print('Backup: consistent manifest/hash, full pg_restore, all table counts and binary documents verified')
    finally:
        with psycopg.connect(root_url, autocommit=True) as admin:
            admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
            admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(restored_name)))


if __name__ == '__main__':
    run()
