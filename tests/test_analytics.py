import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest import mock

from fastapi.testclient import TestClient

from services.api import analytics
from services.api.catalog import DISTRICTS
from services.api.main import app

TODAY = date(2026, 12, 9)  # a Wednesday


def row(district='Bankura', status='Open', days=5, opened_days_ago=2, department='Panchayats and Rural Development',
        categories=('road-construction',), label='Budget Not Disclosed', amount=None, notice_type='Tender notice'):
    return {'district': district, 'status': status, 'closes': (TODAY + timedelta(days=days)).isoformat(),
            'opens': (TODAY - timedelta(days=opened_days_ago)).isoformat(), 'department': department,
            'categories': list(categories), 'budget': {'label': label, 'amount': amount}, 'notice_type': notice_type}


class BuildTests(unittest.TestCase):
    def test_empty_catalogue_gives_zeros_everywhere_and_all_districts(self):
        result = analytics.build([], TODAY)
        self.assertEqual(result['totals']['tenders'], 0)
        self.assertEqual(len(result['districts']), 23)
        self.assertEqual(len(result['closing_by_day']), 14)
        self.assertEqual(len(result['published_by_week']), 8)
        self.assertEqual(result['budget']['official_value_total'], '0')

    def test_every_district_has_a_position_inside_west_bengal(self):
        self.assertEqual(set(analytics.DISTRICT_POSITIONS), set(DISTRICTS))
        for name, (lat, lon) in analytics.DISTRICT_POSITIONS.items():
            self.assertTrue(21.5 < lat < 27.5 and 85.5 < lon < 90.0, name)

    def test_totals_and_status_counts(self):
        rows = [row(), row(), row(status='Closed', days=-3), row(status='Upcoming', days=20),
                row(status='Corrigendum', notice_type='Corrigendum'), row(status='Award notice', notice_type='Award notice'),
                row(district='Howrah', days=3)]
        result = analytics.build(rows, TODAY)
        totals = result['totals']
        self.assertEqual((totals['notices'], totals['tenders'], totals['open']), (7, 5, 3))
        self.assertEqual(totals['closing_in_7_days'], 3)
        self.assertEqual(totals['districts_with_open_tenders'], 2)
        status = {item['name']: item['count'] for item in result['status']}
        self.assertEqual(status, {'Open': 3, 'Closed': 1, 'Upcoming': 1, 'Corrigendum': 1, 'Award notice': 1})

    def test_district_counts_sorted_by_open_then_total(self):
        rows = [row('Howrah'), row('Howrah', status='Closed', days=-1), row('Bankura'), row('Bankura'), row('Nadia', status='Closed', days=-1)]
        districts = {entry['name']: entry for entry in analytics.build(rows, TODAY)['districts']}
        self.assertEqual((districts['Bankura']['open'], districts['Bankura']['total']), (2, 2))
        self.assertEqual((districts['Howrah']['open'], districts['Howrah']['total']), (1, 2))
        self.assertEqual((districts['Nadia']['open'], districts['Nadia']['total']), (0, 1))
        ordered = [entry['name'] for entry in analytics.build(rows, TODAY)['districts']]
        self.assertEqual(ordered[:3], ['Bankura', 'Howrah', 'Nadia'])

    def test_departments_and_work_types_count_open_tenders_only(self):
        rows = [row(department='PWD', categories=('road-construction',)), row(department='PWD', categories=('road-construction', 'drainage')),
                row(department='Health', categories=()), row(department='PWD', status='Closed', days=-2)]
        result = analytics.build(rows, TODAY)
        self.assertEqual(result['departments'], [{'name': 'PWD', 'count': 2}, {'name': 'Health', 'count': 1}])
        self.assertEqual(result['work_type_unclassified'], 1)
        counts = {item['count'] for item in result['work_types']}
        self.assertEqual(max(counts), 2)
        self.assertEqual(sum(item['count'] for item in result['work_types']), 3)

    def test_missing_department_is_labelled_not_hidden(self):
        result = analytics.build([row(department='')], TODAY)
        self.assertEqual(result['departments'], [{'name': 'Not stated', 'count': 1}])

    def test_closing_calendar_covers_fourteen_days_from_today(self):
        rows = [row(days=0), row(days=0), row(days=13), row(days=14), row(days=-1, status='Closed')]
        days = analytics.build(rows, TODAY)['closing_by_day']
        self.assertEqual(days[0], {'date': '2026-12-09', 'count': 2})
        self.assertEqual(days[13], {'date': '2026-12-22', 'count': 1})
        self.assertEqual(sum(item['count'] for item in days), 3)  # day 14 is past the window, closed ones never count

    def test_weekly_publishing_buckets_start_on_monday(self):
        rows = [row(opened_days_ago=0), row(opened_days_ago=2), row(opened_days_ago=3), row(opened_days_ago=40)]
        weeks = {item['week_start']: item['count'] for item in analytics.build(rows, TODAY)['published_by_week']}
        self.assertEqual(weeks['2026-12-07'], 2)  # Mon 7 Dec: opened Wed 9 and Mon 7
        self.assertEqual(weeks['2026-11-30'], 1)  # opened Sun 6 Dec belongs to the week of 30 Nov
        self.assertNotIn('2026-10-30', weeks)
        self.assertEqual(list(weeks)[-1], '2026-12-07')
        self.assertEqual(len(weeks), 8)

    def test_money_totals_use_official_budgets_only(self):
        rows = [row(label='Official Budget', amount='1000000.50'), row(label='Official Budget', amount='250000'),
                row(label='Estimated Budget', amount='99999999'), row(), row(label='Official Budget', amount='5', status='Closed', days=-1)]
        budget = analytics.build(rows, TODAY)['budget']
        self.assertEqual(budget['official_value_total'], '1250000.50')
        self.assertEqual(budget['official_value_count'], 2)
        types = {item['name']: item['count'] for item in budget['open_by_budget_type']}
        self.assertEqual(types, {'Official Budget': 2, 'Estimated Budget': 1, 'Budget Not Disclosed': 1})

    def test_top_lists_are_capped_and_ties_break_alphabetically(self):
        rows = [row(department=f'Dept {chr(65 + i)}') for i in range(15)]
        result = analytics.build(rows, TODAY)
        self.assertEqual(len(result['departments']), analytics.TOP)
        self.assertEqual([item['name'] for item in result['departments']][:3], ['Dept A', 'Dept B', 'Dept C'])

    def test_notes_state_the_limits(self):
        text = ' '.join(analytics.build([], TODAY)['notes'])
        self.assertIn('not of all tenders', text)
        self.assertIn('official budgets only', text)
        self.assertIn('No boundaries', text)


class ApiTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db',
                                                       'ANTHROPIC_API_KEY': ''}))
        self.client = self.enterContext(TestClient(app))

    def test_endpoint_is_public_uncached_and_matches_the_catalogue(self):
        response = self.client.get('/api/analytics')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        data = response.json()
        listed = self.client.get('/api/tenders').json()
        self.assertEqual(data['totals']['notices'], len(listed))
        self.assertEqual(data['totals']['open'], sum(1 for item in listed if item['status'] == 'Open'))
        self.assertEqual(sum(entry['total'] for entry in data['districts']), data['totals']['tenders'])

    def test_page_route_serves_the_app(self):
        response = self.client.get('/analytics')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/html', response.headers['content-type'])


if __name__ == '__main__':
    unittest.main()
