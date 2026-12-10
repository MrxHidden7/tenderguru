"""Consistent online backups of the SQLite database, with verification and restore.

    python -m services.api.backup create            # new backup in the backups folder, old ones pruned
    python -m services.api.backup verify FILE       # integrity check and row counts
    python -m services.api.backup restore FILE      # put a backup in place (the current database is kept aside first)

The backup uses SQLite's online backup API, so it is safe while the site is running. A backup is only reported as made
after it has been reopened and checked.
"""
import argparse
import gzip
import os
import shutil
import sqlite3
import sys
import time
from pathlib import Path

KEEP_DEFAULT = 14


def database_path():
    from .catalog import ROOT
    return Path(os.environ.get('TENDERGURU_DB', str(ROOT / 'tenderguru.sqlite3')))


def backup_folder():
    return Path(os.environ.get('TENDERGURU_BACKUPS', str(database_path().parent / 'backups')))


def counts(path):
    """Row counts of every table, after an integrity check. Raises ValueError if the file is not a sound database."""
    try:
        db = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    except sqlite3.Error as error:
        raise ValueError(f'Cannot open {path}: {error}')
    try:
        try:
            result = db.execute('PRAGMA integrity_check').fetchone()[0]
            if result != 'ok':
                raise ValueError(f'Integrity check failed: {result}')
            tables = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            return {name: db.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in tables}
        except sqlite3.DatabaseError as error:
            raise ValueError(f'Not a sound database: {error}')
    finally:
        db.close()


def create(keep=KEEP_DEFAULT, source=None, folder=None, now=None):
    from . import database
    if database.postgres_enabled():
        if source is not None:
            raise ValueError('Explicit SQLite backup sources cannot be combined with PostgreSQL mode')
        from .postgres_backup import create as create_postgres
        return create_postgres(keep, folder or backup_folder(), now)
    source = Path(source or database_path())
    folder = Path(folder or backup_folder())
    if not source.exists():
        raise FileNotFoundError(f'No database at {source}')
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S', time.gmtime(now or time.time()))
    raw = folder / f'tenderguru-{stamp}.sqlite3'
    target = folder / (raw.name + '.gz')
    live, copy = sqlite3.connect(source, timeout=30), sqlite3.connect(raw)
    try:
        live.backup(copy)
    finally:
        copy.close()
        live.close()
    try:
        found = counts(raw)
        with raw.open('rb') as src, gzip.open(target, 'wb') as out:
            shutil.copyfileobj(src, out)
    finally:
        raw.unlink(missing_ok=True)
    prune(folder, keep)
    return target, found


def prune(folder, keep):
    files = sorted(Path(folder).glob('tenderguru-*.sqlite3.gz'))
    for old in files[:-keep] if keep > 0 else []:
        old.unlink()


def restore(backup, destination=None):
    """Replace the database with a backup. The backup is verified first, and the current file is moved aside, not deleted."""
    from . import database
    if database.postgres_enabled():
        raise ValueError('Restore PostgreSQL archives into an empty separate database with pg_restore; SQLite restore is disabled in PostgreSQL mode')
    backup, destination = Path(backup), Path(destination or database_path())
    scratch = destination.with_name(destination.name + '.restoring')
    if backup.suffix == '.gz':
        with gzip.open(backup, 'rb') as src, scratch.open('wb') as out:
            shutil.copyfileobj(src, out)
    else:
        shutil.copyfile(backup, scratch)
    try:
        found = counts(scratch)
    except ValueError:
        scratch.unlink(missing_ok=True)
        raise
    aside = None
    if destination.exists():
        aside = destination.with_name(destination.name + '.before-restore-' + time.strftime('%Y%m%d-%H%M%S'))
        destination.replace(aside)
    for leftover in ('-wal', '-shm'):  # stale journals of the replaced file must not be applied to the restored one
        Path(str(destination) + leftover).unlink(missing_ok=True)
    scratch.replace(destination)
    return aside, found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='action', required=True)
    make = sub.add_parser('create')
    make.add_argument('--keep', type=int, default=int(os.environ.get('TENDERGURU_BACKUP_KEEP', KEEP_DEFAULT)))
    sub.add_parser('verify').add_argument('file')
    sub.add_parser('restore').add_argument('file')
    options = parser.parse_args(argv)
    try:
        if options.action == 'create':
            target, found = create(options.keep)
            print(f'BACKUP_OK {target} ({target.stat().st_size} bytes, {sum(found.values())} rows in {len(found)} tables)')
        elif options.action == 'verify':
            path = Path(options.file)
            if path.suffix == '.gz':
                with gzip.open(path, 'rb') as src, open(str(path) + '.check', 'wb') as out:
                    shutil.copyfileobj(src, out)
                try:
                    found = counts(str(path) + '.check')
                finally:
                    Path(str(path) + '.check').unlink(missing_ok=True)
            else:
                found = counts(path)
            print('VERIFIED', found)
        else:
            aside, found = restore(options.file)
            print('RESTORED', found, 'previous database kept at', aside)
    except (ValueError, FileNotFoundError) as error:
        print('FAILED:', error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
