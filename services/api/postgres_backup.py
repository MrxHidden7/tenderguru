"""Consistent PostgreSQL custom-format archives with row-count manifests.

Restore archives into a separate, empty database with pg_restore. Verify counts
against the manifest before switching traffic. RDS automated backups/PITR should
also be enabled by the operator; a local archive is not off-server protection.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import uuid

from . import catalog
from .migrate_postgres import identifier


def tool(command):
    from psycopg.conninfo import conninfo_to_dict
    from psycopg.pq import Conninfo
    # Expand URI settings into libpq's documented environment parameters.
    # PGDATABASE itself is a database name, not a reliable URI transport for
    # all command-line client versions. Clear inherited PG routing settings.
    variables = {option.keyword.decode(): option.envvar.decode() for option in Conninfo.get_defaults() if option.envvar}
    env = {key: value for key, value in os.environ.items() if key not in variables.values()}
    env['PGCONNECT_TIMEOUT'] = '10'
    for key, value in conninfo_to_dict(os.environ['TENDERGURU_DATABASE_URL']).items():
        if key not in variables:
            raise ValueError('Database URL uses an option unavailable to PostgreSQL backup clients')
        env[variables[key]] = value
    # URL/password never appears in argv or subprocess output.
    try:
        result = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError('PostgreSQL backup tool unavailable or timed out') from error
    if result.returncode:
        raise ValueError('PostgreSQL backup tool failed; check client/server compatibility and database permissions')
    return result


def create(keep, folder, now=None):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S', time.gmtime(now or time.time()))
    target = folder / f'tenderguru-{stamp}-{uuid.uuid4().hex[:8]}.pgdump'
    temporary = target.with_suffix('.partial')
    manifest = target.with_suffix('.pgdump.json')
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(descriptor)
        # Export the same MVCC snapshot to pg_dump and our row-count manifest.
        with catalog.connect() as db:
            db.raw.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            snapshot = db.raw.execute('SELECT pg_export_snapshot()').fetchone()[0]
            tables = [row[0] for row in db.raw.execute("SELECT table_name FROM information_schema.tables "
                      "WHERE table_schema=current_schema() AND table_type='BASE TABLE' ORDER BY table_name")]
            counts = {table: db.raw.execute('SELECT COUNT(*) FROM ' + identifier(table)).fetchone()[0] for table in tables}
            tool(['pg_dump', '--format=custom', '--no-owner', '--no-privileges', '--snapshot=' + snapshot, '--file=' + str(temporary)])
        temporary.chmod(0o600)
        tool(['pg_restore', '--list', str(temporary)])
        with temporary.open('rb') as archive:
            checksum = hashlib.file_digest(archive, 'sha256').hexdigest()
        manifest.write_text(json.dumps({'tables': counts, 'sha256': checksum, 'format': 'PostgreSQL custom archive'}, indent=2))
        manifest.chmod(0o600)
        temporary.replace(target)
    except Exception:
        temporary.unlink(missing_ok=True)
        manifest.unlink(missing_ok=True)
        raise
    files = sorted(folder.glob('tenderguru-*.pgdump'))
    for old in files[:-keep] if keep > 0 else []:
        old.unlink()
        old.with_suffix('.pgdump.json').unlink(missing_ok=True)
    return target, counts
