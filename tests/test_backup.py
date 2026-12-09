import gzip
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from services.api import backup


def make_database(path, rows):
    db = sqlite3.connect(path)
    db.execute('CREATE TABLE tenders(id TEXT, title TEXT)')
    db.executemany('INSERT INTO tenders VALUES (?,?)', [(str(i), f'Tender {i}') for i in range(rows)])
    db.commit()
    db.close()


class BackupTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.db = self.root / 'live.sqlite3'
        make_database(self.db, 25)

    def test_backup_is_compressed_checked_and_restorable_with_all_rows(self):
        target, found = backup.create(source=self.db, folder=self.root / 'b')
        self.assertTrue(target.name.endswith('.sqlite3.gz'))
        self.assertEqual(found, {'tenders': 25})
        # the actual restore drill: lose the database, bring it back from the backup
        self.db.unlink()
        aside, restored = backup.restore(target, self.db)
        self.assertIsNone(aside)
        self.assertEqual(restored, {'tenders': 25})
        self.assertEqual(sqlite3.connect(self.db).execute('SELECT COUNT(*) FROM tenders').fetchone()[0], 25)

    def test_backup_while_the_site_is_writing_is_consistent(self):
        writer = sqlite3.connect(self.db)
        writer.execute('INSERT INTO tenders VALUES (?,?)', ('x', 'uncommitted'))  # open transaction, not committed
        target, found = backup.create(source=self.db, folder=self.root / 'b')
        writer.rollback()
        writer.close()
        self.assertEqual(found, {'tenders': 25})

    def test_restore_keeps_the_current_database_aside(self):
        target, _ = backup.create(source=self.db, folder=self.root / 'b')
        make_database(self.root / 'other.sqlite3', 3)
        aside, restored = backup.restore(target, self.root / 'other.sqlite3')
        self.assertEqual(restored, {'tenders': 25})
        self.assertEqual(backup.counts(aside), {'tenders': 3})

    def test_a_corrupt_backup_is_refused_and_nothing_is_replaced(self):
        bad = self.root / 'bad.sqlite3.gz'
        with gzip.open(bad, 'wb') as out:
            out.write(b'this is not a database' * 100)
        with self.assertRaises(ValueError):
            backup.restore(bad, self.db)
        self.assertEqual(backup.counts(self.db), {'tenders': 25})
        self.assertFalse((self.root / 'live.sqlite3.restoring').exists())

    def test_old_backups_are_pruned_to_the_newest_few(self):
        for index in range(5):
            backup.create(keep=3, source=self.db, folder=self.root / 'b', now=1_700_000_000 + index * 86400)
        names = sorted(path.name for path in (self.root / 'b').glob('*.gz'))
        self.assertEqual(len(names), 3)
        self.assertEqual(names, sorted(names))
        self.assertTrue(names[-1] > names[0])

    def test_missing_database_is_reported(self):
        with self.assertRaises(FileNotFoundError):
            backup.create(source=self.root / 'nope.sqlite3', folder=self.root / 'b')

    def test_command_line_create_and_verify(self):
        with mock.patch.dict(os.environ, {'TENDERGURU_DB': str(self.db), 'TENDERGURU_BACKUPS': str(self.root / 'cli')}):
            self.assertEqual(backup.main(['create']), 0)
            made = next((self.root / 'cli').glob('*.gz'))
            self.assertEqual(backup.main(['verify', str(made)]), 0)
            self.assertEqual(backup.main(['verify', str(self.root / 'missing.gz')]), 1)


if __name__ == '__main__':
    unittest.main()
