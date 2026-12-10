"""Copy a consistent SQLite snapshot into an EMPTY PostgreSQL database.

Set TENDERGURU_DATABASE_URL securely, stop writers before the final cutover,
then run: python -m services.api.migrate_postgres /data/tenderguru.sqlite3
The source is read-only. Target schema/data creation is one transaction and
commits only after every source row matches. Nonempty targets are refused.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from . import catalog, database


def identifier(name):
    if not re.fullmatch(r'[a-z_][a-z0-9_]*', name):
        raise ValueError('Unsupported database identifier')
    return '"' + name + '"'


def digest_rows(rows):
    digest = hashlib.sha256()
    fingerprints = []
    count = 0
    for row in rows:
        values = [dict(binary=base64.b64encode(bytes(value)).decode()) if isinstance(value, (bytes, memoryview))
                  else value for value in row]
        encoded = json.dumps(values, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
        fingerprints.append(hashlib.sha256(encoded).digest())
        count += 1
    for fingerprint in sorted(fingerprints):
        digest.update(fingerprint)
    return count, digest.hexdigest()


def migrate(source):
    if not database.postgres_enabled():
        raise ValueError('Set TENDERGURU_DATABASE_URL for the empty destination')
    source = Path(source).resolve(strict=True)
    with tempfile.TemporaryDirectory() as folder:
        snapshot = sqlite3.connect(str(Path(folder) / 'snapshot.db'))
        live = sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)
        try:
            live.backup(snapshot)
            if snapshot.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('Source database integrity check failed')
            if snapshot.execute('PRAGMA foreign_key_check').fetchone():
                raise ValueError('Source contains invalid foreign keys')
            tables = {row[0] for row in snapshot.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
            if not {'users', 'tenders'}.issubset(tables):
                raise ValueError('Source is not an initialized TenderGuru catalogue')
            report = {}
            with catalog.connect() as target:
                target.execute('BEGIN IMMEDIATE')
                if target.raw.execute("SELECT 1 FROM information_schema.tables WHERE table_schema=current_schema() LIMIT 1").fetchone():
                    raise ValueError('Destination schema must be empty; existing data was not changed')
                catalog.initialize(db=target, seed=False)
                destination = {row[0] for row in target.raw.execute("SELECT table_name FROM information_schema.tables WHERE table_schema=current_schema()")}
                if tables - destination:
                    raise ValueError('Unsupported source tables; update the application before migrating')
                pending = set(tables)
                while pending:
                    ready = sorted(name for name in pending if not {r[2] for r in snapshot.execute(
                        'PRAGMA foreign_key_list(' + identifier(name) + ')')} & pending)
                    if not ready:
                        raise ValueError('Cyclic source foreign keys require a reviewed migration')
                    for name in ready:
                        columns = [row[1] for row in snapshot.execute('PRAGMA table_info(' + identifier(name) + ')')]
                        expected, _ = target._table(name)
                        if columns != expected:
                            raise ValueError('Schema differs for table ' + name)
                        names = ','.join(map(identifier, columns))
                        query = 'SELECT ' + names + ' FROM ' + identifier(name)
                        insert = 'INSERT INTO ' + identifier(name) + '(' + names + ') VALUES (' + ','.join(['%s'] * len(columns)) + ')'
                        cursor = snapshot.execute(query)
                        while rows := cursor.fetchmany(500):
                            with target.raw.cursor() as writer:
                                writer.executemany(insert, rows)
                        expected_count, expected_hash = digest_rows(snapshot.execute(query))
                        actual_count, actual_hash = digest_rows(target.raw.execute(query))
                        if (expected_count, expected_hash) != (actual_count, actual_hash):
                            raise ValueError('Verification failed for table ' + name)
                        if name in database.IDENTITIES:
                            sequence = target.raw.execute('SELECT pg_get_serial_sequence(%s,%s)', (name, 'id')).fetchone()[0]
                            maximum = target.raw.execute('SELECT MAX(id) FROM ' + identifier(name)).fetchone()[0]
                            target.raw.execute('SELECT setval(%s,%s,%s)', (sequence, max(maximum or 1, 1), maximum is not None))
                        report[name] = {'rows': actual_count, 'sha256': actual_hash}
                    pending.difference_update(ready)
            return report
        finally:
            live.close()
            snapshot.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    args = parser.parse_args()
    try:
        report = migrate(args.source)
    except Exception as error:
        # Driver exceptions can contain server/user details: keep credentials out.
        print('Migration failed:', str(error) if isinstance(error, (ValueError, FileNotFoundError)) else type(error).__name__)
        return 1
    print(json.dumps({'state': 'verified_and_committed', 'tables': report}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
