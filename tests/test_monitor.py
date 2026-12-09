import json
import os
import sqlite3
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from services.api import monitor
from services.api.catalog import connect, initialize

NOW = time.time()


def stamp(hours_ago):
    return (datetime.fromtimestamp(NOW, timezone.utc) - timedelta(hours=hours_ago)).isoformat()


class MonitorCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_DB': str(self.root / 't.db'),
                                                       'TENDERGURU_BACKUPS': str(self.root / 'backups'),
                                                       'TENDERGURU_ALERT_WEBHOOK': '', 'TENDERGURU_ALERT_EMAIL': '',
                                                       'TENDERGURU_BACKUP_BUCKET': '', 'TENDERGURU_SMTP_HOST': ''}))
        initialize()

    def sync(self, hours_ago, error=None):
        with connect() as db:
            db.execute('INSERT INTO source_runs(district,checked_at,records,error) VALUES (?,?,?,?)',
                       ('Bankura', stamp(hours_ago), 0 if error else 5, error))

    def backup_file(self, hours_ago):
        folder = self.root / 'backups'
        folder.mkdir(exist_ok=True)
        path = folder / 'tenderguru-20260101-000000.sqlite3.gz'
        path.write_bytes(b'x')
        os.utime(path, (NOW - hours_ago * 3600,) * 2)


class CheckTests(MonitorCase):
    def test_healthy_when_sync_and_backup_are_recent(self):
        self.sync(2)
        self.backup_file(5)
        self.assertEqual(monitor.check(NOW), [])

    def test_never_synced_and_no_backup_are_reported(self):
        problems = monitor.check(NOW)
        self.assertTrue(any('never run' in text for text in problems))
        self.assertTrue(any('no database backup' in text for text in problems))

    def test_stale_sync_and_stale_backup(self):
        self.sync(30)
        self.backup_file(50)
        problems = monitor.check(NOW)
        self.assertTrue(any('sync has not run for 30 hours' in text for text in problems))
        self.assertTrue(any('backup is 50 hours old' in text for text in problems))

    def test_every_district_failing_is_reported_but_one_success_is_not(self):
        self.backup_file(1)
        self.sync(3, 'TimeoutError: slow')
        self.sync(2, 'TimeoutError: slow')
        self.assertTrue(any('Every district failed' in text for text in monitor.check(NOW)))
        self.sync(1)
        self.assertEqual(monitor.check(NOW), [])

    def test_empty_catalogue_is_reported(self):
        self.sync(1)
        self.backup_file(1)
        with connect() as db:
            db.execute('DELETE FROM tenders')
        self.assertIn('The database holds no tenders.', monitor.check(NOW))

    def test_offsite_backup_is_only_required_once_configured(self):
        self.sync(1)
        self.backup_file(1)
        self.assertEqual(monitor.check(NOW), [])
        with mock.patch.dict(os.environ, {'TENDERGURU_BACKUP_BUCKET': 'my-bucket'}):
            self.assertTrue(any('never completed' in text for text in monitor.check(NOW)))
            (self.root / 'offsite-last').write_text(str(NOW - 3600))
            self.assertEqual(monitor.check(NOW), [])
            (self.root / 'offsite-last').write_text(str(NOW - 40 * 3600))
            self.assertTrue(any('off-server backup was 40 hours ago' in text for text in monitor.check(NOW)))

    def test_nearly_full_disk_is_reported(self):
        self.sync(1)
        self.backup_file(1)
        usage = mock.Mock(total=100, free=4)
        with mock.patch('services.api.monitor.shutil.disk_usage', return_value=usage):
            self.assertTrue(any('96% full' in text for text in monitor.check(NOW)))

    def test_unreadable_database_is_reported_not_raised(self):
        (self.root / 't.db').write_bytes(b'this is not a database' * 200)
        problems = monitor.check(NOW)
        self.assertEqual(len(problems), 1)
        self.assertIn('could not be read', problems[0])


class DecideTests(unittest.TestCase):
    def test_new_problem_alerts_then_stays_quiet_then_repeats_after_a_day(self):
        message, state = monitor.decide(['disk full'], {}, 1000)
        self.assertIn('disk full', message)
        self.assertIsNone(monitor.decide(['disk full'], state, 1000 + 3600)[0])
        self.assertIsNotNone(monitor.decide(['disk full'], state, 1000 + 25 * 3600)[0])

    def test_a_changed_set_alerts_again_and_recovery_is_announced(self):
        _, state = monitor.decide(['a'], {}, 1000)
        message, state = monitor.decide(['a', 'b'], state, 1100)
        self.assertIn('- b', message)
        message, state = monitor.decide([], state, 1200)
        self.assertIn('recovered', message)
        self.assertEqual(monitor.decide([], state, 1300)[0], None)

    def test_healthy_from_the_start_says_nothing(self):
        self.assertIsNone(monitor.decide([], {}, 1000)[0])


class RunTests(MonitorCase):
    def test_alert_is_sent_once_and_state_is_kept(self):
        with mock.patch.dict(os.environ, {'TENDERGURU_ALERT_WEBHOOK': 'https://hooks.example.test/x'}), \
                mock.patch('services.api.monitor.urllib.request.urlopen') as opened:
            self.assertTrue(monitor.run(NOW))
            self.assertTrue(monitor.run(NOW + 60))
        self.assertEqual(opened.call_count, 1)
        body = json.loads(opened.call_args.args[0].data)
        self.assertIn('needs attention', body['text'])
        self.assertEqual(body['text'], body['content'])

    def test_failed_alert_is_retried_next_run(self):
        with mock.patch.dict(os.environ, {'TENDERGURU_ALERT_WEBHOOK': 'https://hooks.example.test/x'}), \
                mock.patch('services.api.monitor.urllib.request.urlopen', side_effect=OSError('down')) as opened:
            monitor.run(NOW)
            monitor.run(NOW + 60)
        self.assertEqual(opened.call_count, 2)

    def test_non_https_webhook_is_never_called(self):
        with mock.patch.dict(os.environ, {'TENDERGURU_ALERT_WEBHOOK': 'http://insecure.example.test/x'}), \
                mock.patch('services.api.monitor.urllib.request.urlopen') as opened:
            monitor.run(NOW)
        opened.assert_not_called()

    def test_email_channel_uses_the_account_mailer(self):
        with mock.patch.dict(os.environ, {'TENDERGURU_ALERT_EMAIL': 'ops@example.test'}), \
                mock.patch('services.api.monitor.accounts.send', return_value=True) as sent:
            monitor.run(NOW)
        self.assertEqual(sent.call_args.args[0], 'ops@example.test')

    def test_cli_exit_codes(self):
        self.assertEqual(monitor.main(['check']), monitor.EXIT_PROBLEMS)
        self.sync(0.1)
        self.backup_file(0.1)
        self.assertEqual(monitor.main(['check']), 0)


if __name__ == '__main__':
    unittest.main()
