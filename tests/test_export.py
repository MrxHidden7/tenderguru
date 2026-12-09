import csv
import io
import os
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from services.api.main import app, csv_cell


class CellTests(unittest.TestCase):
    def test_formula_characters_are_defused(self):
        for text in ('=1+1', '+SUM(A1)', '-2', '@cmd', '\tx'):
            self.assertTrue(csv_cell(text).startswith("'"), text)

    def test_plain_text_numbers_and_none_are_unchanged(self):
        self.assertEqual(csv_cell('Goalbari road'), 'Goalbari road')
        self.assertEqual(csv_cell(1500), '1500')
        self.assertEqual(csv_cell(None), '')


class ExportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db',
                                                       'ANTHROPIC_API_KEY': ''}))
        self.client = self.enterContext(TestClient(app))

    def rows(self, query=''):
        response = self.client.get('/api/tenders.csv' + query)
        self.assertEqual(response.status_code, 200)
        return response, list(csv.reader(io.StringIO(response.content.decode('utf-8-sig'))))

    def test_download_headers_and_columns(self):
        response, table = self.rows()
        self.assertTrue(response.headers['content-type'].startswith('text/csv'))
        self.assertIn('attachment; filename="tenderguru-', response.headers['content-disposition'])
        self.assertTrue(response.content.startswith('﻿'.encode()))
        self.assertEqual(table[0][:4], ['Reference', 'Title', 'Department', 'District'])
        self.assertEqual(len(table[0]), 13)

    def test_rows_match_the_json_search_exactly(self):
        for query in ('', '?q=Goalbari', '?district=Bankura&status=Open', '?q=zzzznomatch'):
            wanted = self.client.get('/api/tenders' + query).json()
            _, table = self.rows(query)
            self.assertEqual(len(table) - 1, len(wanted), query)
            self.assertEqual([line[0] for line in table[1:]], [row['reference'] for row in wanted], query)

    def test_page_link_points_back_at_the_tender(self):
        _, table = self.rows('?q=Goalbari')
        self.assertGreaterEqual(len(table), 2)
        self.assertRegex(table[1][-1], r'/tenders/[^/]+$')

    def test_invalid_filter_is_refused_like_the_json_search(self):
        self.assertEqual(self.client.get('/api/tenders.csv?budget_min=10&budget_max=5').status_code, 422)
        self.assertEqual(self.client.get('/api/tenders.csv?status=Bogus').status_code, 422)
