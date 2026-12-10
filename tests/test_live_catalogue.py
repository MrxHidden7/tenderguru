from datetime import date
from unittest import TestCase

from services.api.insight import live_corrigendum_ids


class LiveCorrigendumTests(TestCase):
    def test_tracks_open_parent_and_standalone_notices(self):
        parent = dict(id='parent', district='Bankura', reference='WB/123', opens='2026-12-01', closes='2026-12-15')
        update = dict(parent, id='update', reference='WB-123', notice_type='Corrigendum', closes='2026-12-04')
        standalone = dict(update, id='standalone', reference='Other', closes='2026-12-15')
        expired = dict(standalone, id='expired', closes='2026-12-09')
        upcoming = dict(standalone, id='upcoming', opens='2026-12-11')
        rows = [parent, update, standalone, expired, upcoming]
        self.assertEqual(live_corrigendum_ids(rows, date(2026, 12, 10)), {'update', 'standalone'})
        self.assertEqual(live_corrigendum_ids(rows, date(2026, 12, 16)), set())
        rows.append(dict(parent, id='ambiguous'))
        self.assertEqual(live_corrigendum_ids(rows, date(2026, 12, 10)), {'standalone'})


class CatalogueViewTests(TestCase):
    def test_live_views_keep_archived_rows_available(self):
        from unittest.mock import patch
        from services.api.main import tenders
        today = date(2026, 12, 10)
        base = dict(district='Bankura', department='Works', title='Road work', reference='REF-1',
                    opens='2026-12-01', closes='2026-12-12', budget={'amount':None})
        rows = [dict(base, id='open', status='Open'),
                dict(base, id='closed', status='Closed', reference='REF-2', closes='2026-12-09'),
                dict(base, id='c', status='Corrigendum', notice_type='Corrigendum')]
        with patch('services.api.main.decorated_rows', return_value=rows), patch('services.api.main.today', return_value=today):
            for view, expected in [('Active tenders', {'open'}), ('Live corrigenda', {'c'}),
                                   ('Closed', {'closed'}), ('', {'open','closed','c'})]:
                self.assertEqual({row['id'] for row in tenders.raw(None, status=view)}, expected)
