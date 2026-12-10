import unittest

from services.api import registry
from services.api.source_scope import urls


class SourceScopeTests(unittest.TestCase):
    def test_every_document_row_has_resolvable_sources(self):
        expected = sum(len(table) for table in registry._load('source_requirements.json')['tables'])
        report = registry.source_coverage()
        self.assertEqual(report['document_rows'], expected)
        ids = {row['id'] for row in registry.SOURCES}
        for row in report['requirements']:
            self.assertTrue(row['source_ids'])
            self.assertTrue(set(row['source_ids']) <= ids)
        self.assertFalse(report['complete'])
        self.assertEqual(registry.validate_sources(), [])

    def test_every_prose_requirement_is_preserved(self):
        original = registry._load('source_requirements.json')['paragraphs']
        self.assertEqual([row['text'] for row in registry.ADDITIONAL_SOURCE_REQUIREMENTS], original)
        for row in registry.SOURCES:
            if row['id'].startswith(('scope-', 'paragraph-')):
                self.assertEqual(row['connector_status'], 'not_integrated')
                self.assertIsNone(row['tender_listing_url'])

    def test_combined_domains_and_municipalities(self):
        self.assertEqual(urls('bsf.gov.in / crpf.gov.in'), ['https://bsf.gov.in', 'https://crpf.gov.in'])
        municipalities = [row for row in registry.SOURCES if row.get('source_group') == 'Municipalities by district']
        self.assertTrue(any(row['name'] == 'Bishnupur' and row['scope_district'] == 'Bankura' for row in municipalities))
