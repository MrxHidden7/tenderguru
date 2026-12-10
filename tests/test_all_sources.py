import os
import tempfile
import unittest
from unittest import mock

from services.api import all_sources


class ScheduledCollectionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_DB': folder.name + '/jobs.sqlite3'}))

    def test_failed_district_process_does_not_skip_registry_collection(self):
        with mock.patch.object(all_sources.catalog, 'initialize'), \
             mock.patch.object(all_sources.subprocess, 'run', return_value=mock.Mock(returncode=1)) as district, \
             mock.patch.object(all_sources.source_fetch, 'run') as discover:
            all_sources.once()
        self.assertIn('services.api.district_sources', district.call_args.args[0])
        discover.assert_called_once_with()

    def test_existing_full_pass_prevents_an_overlapping_launch(self):
        with mock.patch.object(all_sources.fcntl, 'flock', side_effect=BlockingIOError), \
             mock.patch.object(all_sources.subprocess, 'run') as district, \
             mock.patch.object(all_sources.source_fetch, 'run') as discover:
            all_sources.once()
        district.assert_not_called()
        discover.assert_not_called()
