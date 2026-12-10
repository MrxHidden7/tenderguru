import os
import tempfile
import unittest
from decimal import Decimal
from unittest import mock

from fastapi.testclient import TestClient

from services.api.budget import budget, format_inr
from services.api.main import app
from services.api import registry


class BudgetRuleTests(unittest.TestCase):
    def test_official_overrides_estimate(self):
        result = budget(official=Decimal('1234567.5'), emd=20000)
        self.assertEqual((result['label'], result['method']), ('Official Budget', 'official'))
        self.assertFalse(result['estimated'])
        self.assertNotIn('tooltip', result)

    def test_default_emd_x50(self):
        cases = {2000: '100000.00', 5000: '250000.00', 10000: '500000.00', 20000: '1000000.00',
                 50000: '2500000.00', 100000: '5000000.00', 200000: '10000000.00', 1000000: '50000000.00'}
        for emd, expected in cases.items():
            result = budget(emd=emd)
            self.assertEqual(result['amount'], expected, emd)
            self.assertEqual(result['label'], 'Estimated Budget')
            self.assertEqual(result['method'], 'emd_x50')
            self.assertTrue(result['tooltip'].startswith('Estimated using EMD × 50'))

    def test_display_uses_indian_grouping(self):
        self.assertEqual(budget(emd=20000)['display'], '₹10,00,000')
        self.assertEqual(budget(emd=100000)['display'], '₹50,00,000')
        self.assertEqual(budget(emd=1000000)['display'], '₹5,00,00,000')

    def test_explicit_percentage_overrides_default(self):
        result = budget(emd=4000, percentage=4)
        self.assertEqual((result['amount'], result['method']), ('100000.00', 'emd_percentage'))
        self.assertEqual(budget(emd=3000, percentage='2.5')['amount'], '120000.00')

    def test_no_estimate_cases(self):
        self.assertEqual(budget(emd=0)['reason'], 'EMD is zero')
        self.assertEqual(budget()['label'], 'Budget Not Disclosed')
        self.assertEqual(budget(emd=1000, percentage=0)['label'], 'Budget Not Disclosed')
        for kind in ('fixed', 'capped', 'ambiguous', 'exempt', 'something-new'):
            result = budget(emd=1000, kind=kind)
            self.assertIsNone(result['amount'], kind)
            self.assertIsNone(result['display'], kind)

    def test_invalid_values_rejected(self):
        for bad in ({'emd': -1}, {'official': -5}, {'emd': 100, 'percentage': -2},
                    {'emd': 100, 'percentage': 101}, {'emd': float('nan')}, {'emd': float('inf')}):
            with self.assertRaises(ValueError, msg=bad):
                budget(**bad)

    def test_decimal_precision_kept(self):
        self.assertEqual(budget(emd='1234.56')['amount'], '61728.00')
        self.assertEqual(budget(emd='0.01')['amount'], '0.50')
        self.assertEqual(budget(emd=0.1)['amount'], '5.00')

    def test_format_inr(self):
        self.assertEqual(format_inr(0), '₹0')
        self.assertEqual(format_inr(999), '₹999')
        self.assertEqual(format_inr(1000), '₹1,000')
        self.assertEqual(format_inr(100000), '₹1,00,000')
        self.assertEqual(format_inr(Decimal('12345678.9')), '₹1,23,45,678.90')
        self.assertIsNone(format_inr(None))


class RegistryTests(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(registry.DEPARTMENT_NAMES), 54)
        self.assertEqual(len(registry.DISTRICT_REGISTRY), 23)
        self.assertEqual(len({row['name'] for row in registry.DISTRICT_REGISTRY}), 23)
        self.assertEqual(len(registry.HIERARCHY), 10)

    def test_district_aliases(self):
        self.assertEqual(registry.resolve_district('Calcutta'), 'Kolkata')
        self.assertEqual(registry.resolve_district('west  midnapore'), 'Paschim Medinipur')
        self.assertEqual(registry.resolve_district('Koch Bihar'), 'Cooch Behar')
        self.assertEqual(registry.resolve_district('Bankura'), 'Bankura')
        self.assertIsNone(registry.resolve_district('Atlantis'))

    def test_find_districts_in_text(self):
        self.assertEqual(registry.find_districts('Road works in Bankura and Purulia'), ['Bankura', 'Purulia'])
        self.assertEqual(registry.find_districts('nothing here'), [])

    def test_departments(self):
        self.assertEqual(registry.resolve_department('public works'), 'Public Works')
        self.assertIsNone(registry.resolve_department('Ministry of Nothing'))

    def test_categories_unique(self):
        slugs = [row['slug'] for row in registry.CATEGORIES]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertGreaterEqual(len(slugs), 38)
        self.assertEqual(registry.category_by_slug('road-construction')['name'], 'Road construction')

    def test_source_registry_is_honest(self):
        self.assertEqual(registry.validate_sources(), [])
        by_id = {row['id']: row for row in registry.SOURCES}
        self.assertEqual(by_id['wb-eprocurement']['connector_status'], 'not_integrated')
        self.assertEqual(by_id['gem-bidplus']['connector_status'], 'not_integrated')
        self.assertFalse([r for r in registry.SOURCES if r['connector_status'] == 'integrated'])


class RegistryApiTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/test.db'}))
        self.client = self.enterContext(TestClient(app))

    def test_registry_endpoints(self):
        self.assertEqual(len(self.client.get('/api/districts').json()), 23)
        self.assertEqual(len(self.client.get('/api/departments').json()['departments']), 54)
        self.assertGreaterEqual(len(self.client.get('/api/categories').json()), 38)
        sources = self.client.get('/api/sources').json()
        self.assertEqual(sources['summary']['sources'], len(sources['sources']))
        coverage = self.client.get('/api/sources/coverage')
        self.assertEqual(coverage.status_code, 200)
        self.assertEqual(coverage.json()['document_rows'], 252)
        self.assertFalse(coverage.json()['complete'])

    def test_budget_endpoint(self):
        body = self.client.get('/api/budget?emd=20000').json()
        self.assertEqual((body['label'], body['display']), ('Estimated Budget', '₹10,00,000'))
        self.assertEqual(self.client.get('/api/budget?emd=-1').status_code, 422)
        self.assertEqual(self.client.get('/api/budget?emd=0').json()['label'], 'Budget Not Disclosed')
        self.assertEqual(self.client.get('/api/budget?official=500&emd=20000').json()['label'], 'Official Budget')


if __name__ == '__main__':
    unittest.main()
