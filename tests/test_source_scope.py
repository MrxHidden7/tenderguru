import unittest

from services.api import registry
from services.api.source_scope import expand, report, urls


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
                # Only a hijacked domain is switched off; every other seed stays an unverified seed.
                expected = 'disabled' if row.get('access_state') == 'compromised_domain' else 'not_integrated'
                self.assertEqual(row['connector_status'], expected)
                if row['tender_listing_url'] is not None:
                    self.assertEqual(row['tender_listing_url'], row['publication_route']['url'])
                    self.assertTrue(row['publication_route']['evidence_url'].startswith('https://'))

    def test_combined_domains_and_municipalities(self):
        self.assertEqual(urls('bsf.gov.in / crpf.gov.in'), ['https://bsf.gov.in', 'https://crpf.gov.in'])
        municipalities = [row for row in registry.SOURCES if row.get('source_group') == 'Municipalities by district']
        self.assertTrue(any(row['name'] == 'Bishnupur' and row['scope_district'] == 'Bankura' for row in municipalities))


    def test_live_check_corrections_are_applied_without_editing_the_directory(self):
        rows = {row['id']: row for row in registry.SOURCES}
        moved = next(row for row in registry.SOURCES if row.get('listed_url') == 'https://morth.nic.in')
        self.assertEqual(moved['base_url'], 'https://morth.gov.in')
        hijacked = next(row for row in registry.SOURCES if row.get('base_url') == 'https://wbbpe.org')
        self.assertEqual((hijacked['connector_status'], hijacked['access_state']), ('disabled', 'compromised_domain'))
        self.assertEqual(rows['wb-eprocurement']['collection_scope'], 'public_latest_only')
        self.assertIn('verification', rows['wb-eprocurement']['access_restrictions'])
        hooghly = next(row for row in registry.source_coverage()['requirements'] if row['name'] == 'Hooghly')
        self.assertEqual(hooghly['source_ids'], ['hooghly-district'])  # hooghly.nic.in is the same site as the connector's
        directory = registry._load('source_requirements.json')
        self.assertIn({'name': 'MoRTH', 'route': 'morth.nic.in'}, directory['tables'][10])

    def test_status_reflects_running_connectors_and_live_checks(self):
        spec = {'tables': [[]] + [[{'name': 'Bankura', 'route': 'https://bankura.gov.in'},
                                   {'name': 'Kolkata', 'route': 'https://kolkata.gov.in'}]], 'paragraphs': []}
        existing = [{'id': 'bankura-district', 'district': 'Bankura', 'domain': 'bankura.gov.in',
                     'connector_status': 'connector_available'}]
        sources, requirements, prose = expand(spec, existing, {})
        checks = {'checked': '2026-12-10', 'summary': {'unreachable': 1},
                  'results': {'https://kolkata.gov.in': {'state': 'unreachable', 'detail': 'no DNS record'}}}
        result = report(sources, requirements, prose, checks)
        self.assertEqual([row['status'] for row in result['requirements']], ['collecting', 'integration_required'])
        self.assertEqual(result['requirements'][1]['checks'], [{'url': 'https://kolkata.gov.in', 'state': 'unreachable',
                                                               'detail': 'no DNS record'}])
        self.assertEqual(result['check_summary'], {'unreachable': 1})
