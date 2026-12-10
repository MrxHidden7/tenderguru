import json
import os
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from unittest import mock

import pymupdf
from fastapi.testclient import TestClient

from services.api import ai, aiextra, insight
from services.api.main import app

BOQ_PAGES = [
    'SCHEDULE OF ITEMS\n1 Earthwork in excavation  cum  100  250.00  25000.00\n2 Brick masonry  cum  40  6000.00  250000.00\n3 Plastering  sqm  200',
]
CORR_PAGES = ['CORRIGENDUM\nThe last date of bid submission is extended from 20.01.2027 to 05.02.2027.\nAll other terms remain unchanged.']


def pdf(pages):
    document = pymupdf.open()
    for text in pages:
        page = document.new_page()
        for i, line in enumerate(text.split('\n')):
            page.insert_text((40, 60 + 14 * i), line, fontsize=9)
    return document.tobytes()


def boq_answer():
    return {'items': [
        {'item_no': '1', 'description': 'Earthwork in excavation', 'unit': 'cum', 'quantity': '100', 'rate': '250.00', 'amount': '25000.00',
         'page': 1, 'quote': '1 Earthwork in excavation  cum  100  250.00  25000.00'},
        {'item_no': '2', 'description': 'Brick masonry', 'unit': 'cum', 'quantity': '40', 'rate': '6,000.00', 'amount': '250000.00',
         'page': 1, 'quote': '2 Brick masonry  cum  40  6000.00  250000.00'},
        {'item_no': '3', 'description': 'Plastering', 'unit': 'sqm', 'quantity': '200', 'rate': '', 'amount': '',
         'page': 1, 'quote': '3 Plastering  sqm  200'}]}


class Fake:
    model = 'claude-opus-5-5'

    def __init__(self, answer):
        self.answer, self.calls = answer, 0

    def complete(self, system, user, schema, max_tokens):
        self.calls += 1
        return json.loads(json.dumps(self.answer)), ai.Usage(input_tokens=1500, output_tokens=400)


class ValidationTests(unittest.TestCase):
    def test_arithmetic_is_done_in_code_and_mismatches_are_flagged(self):
        result, rejected = aiextra.validate_boq(boq_answer(), BOQ_PAGES)
        self.assertEqual(rejected, [])
        rows = result['items']
        self.assertEqual(rows[0]['computed_amount'], '25000.00')
        self.assertEqual(rows[1]['rate'], '6000.00')  # thousands separator parsed
        self.assertEqual(rows[1]['computed_amount'], '240000.00')
        self.assertIn('stated amount differs from quantity x rate', rows[1]['flags'])  # 40 x 6000 = 240000, not 250000
        self.assertIn('rate and amount not printed', rows[2]['flags'])
        summary = result['summary']
        self.assertEqual((summary['item_count'], summary['priced_items'], summary['unpriced_items'], summary['flagged_items']), (3, 2, 1, 1))
        self.assertEqual(summary['computed_total'], '265000.00')
        self.assertEqual(summary['stated_total'], '275000.00')

    def test_rounding_is_not_a_mismatch(self):
        answer = {'items': [{'item_no': '1', 'description': 'x item', 'unit': 'm', 'quantity': '3', 'rate': '33.33', 'amount': '100.00',
                             'page': 1, 'quote': '1 Earthwork in excavation  cum'}]}
        result, _ = aiextra.validate_boq(answer, BOQ_PAGES)
        self.assertEqual(result['items'][0]['flags'], [])

    def test_unquoted_or_misplaced_rows_are_dropped(self):
        answer = boq_answer()
        answer['items'] += [
            {'item_no': '4', 'description': 'Invented', 'unit': 'm', 'quantity': '1', 'rate': '1', 'amount': '1', 'page': 1, 'quote': '4 Invented item that is not there'},
            {'item_no': '5', 'description': 'Wrong page', 'unit': 'm', 'quantity': '1', 'rate': '1', 'amount': '1', 'page': 7, 'quote': '1 Earthwork in excavation'},
            {'item_no': '6', 'description': '', 'unit': 'm', 'quantity': '1', 'rate': '1', 'amount': '1', 'page': 1, 'quote': '1 Earthwork in excavation'},
            'junk']
        result, rejected = aiextra.validate_boq(answer, BOQ_PAGES)
        self.assertEqual(len(result['items']), 3)
        self.assertEqual(len(rejected), 4)

    def test_bad_numbers_are_treated_as_missing_not_crashes(self):
        for value in ('abc', '', None, 'NaN', 'Infinity', '-5', True):
            self.assertIsNone(aiextra.number(value), repr(value))
        self.assertEqual(aiextra.number('Rs. 1,23,456/-'), Decimal('123456'))

    def test_empty_boq_and_garbage(self):
        result, _ = aiextra.validate_boq({'items': []}, BOQ_PAGES)
        self.assertEqual(result['summary']['item_count'], 0)
        self.assertIsNone(result['summary']['computed_total'])
        with self.assertRaises(ai.AIError):
            aiextra.validate_boq([], BOQ_PAGES)

    def test_corrigendum_changes_need_a_real_quote(self):
        answer = {'changes': [
            {'kind': 'closing_date', 'description': 'Deadline extended', 'was': '20.01.2027', 'now': '05.02.2027', 'page': 1,
             'quote': 'extended from 20.01.2027 to 05.02.2027'},
            {'kind': 'emd', 'description': 'EMD waived', 'was': '', 'now': '', 'page': 1, 'quote': 'EMD is waived for all bidders'},
            {'kind': 'made_up', 'description': 'x', 'was': '', 'now': '', 'page': 1, 'quote': 'extended from 20.01.2027'}]}
        result, rejected = aiextra.validate_corrigendum(answer, CORR_PAGES)
        self.assertEqual([c['kind'] for c in result['changes']], ['closing_date'])
        self.assertEqual({r['reason'] for r in rejected}, {'quote not found on the cited page', 'unknown kind'})


class LinkingTests(unittest.TestCase):
    def row(self, id, title, notice_type='Tender notice', district='Bankura', reference='', opens='2027-01-01'):
        return {'id': id, 'title': title, 'notice_type': notice_type, 'district': district, 'reference': reference, 'opens': opens}

    def test_corrigenda_link_by_reference_or_title(self):
        target = self.row('t', 'Construction of culvert at Onda', reference='NIT 12/2027')
        rows = [target,
                self.row('c1', 'Corrigendum', 'Corrigendum', reference='nit 12/2027', opens='2027-02-01'),
                self.row('c2', 'Corrigendum to construction of culvert at Onda', 'Corrigendum', opens='2027-03-01'),
                self.row('other', 'Corrigendum of school repair', 'Corrigendum', reference='NIT 99/2027'),
                self.row('elsewhere', 'Corrigendum', 'Corrigendum', district='Purulia', reference='NIT 12/2027'),
                self.row('plain', 'Construction of culvert at Onda', reference='NIT 12/2027')]
        self.assertEqual([r['id'] for r in insight.corrigenda(target, rows)], ['c2', 'c1'])


class ApiTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {'TENDERGURU_RATE_LIMIT': 'off', 'TENDERGURU_DB': folder.name + '/t.db', 'ANTHROPIC_API_KEY': ''}))
        self.enterContext(mock.patch('services.api.ai.today', return_value=date(2026, 12, 10)))
        self.pages = {'boq': pdf(BOQ_PAGES)}
        self.enterContext(mock.patch('services.api.ai.fetch_pdf', side_effect=lambda url: self.pages['boq']))
        self.addCleanup(ai.set_provider, None)
        self.client = self.enterContext(TestClient(app))
        self.client.post('/api/session/signup', json=dict(email='a@example.test', password='a test password for accounts'))
        rows = self.client.get('/api/tenders').json()
        self.tender = next(r for r in rows if r.get('notice_type') not in ('Corrigendum', 'Cancellation notice', 'Award notice'))['id']
        self.url = f'/api/tenders/{self.tender}/boq'

    def test_requires_sign_in_and_unconfigured_is_503(self):
        anonymous = self.enterContext(TestClient(app))
        self.assertEqual(anonymous.post(self.url).status_code, 401)
        self.assertEqual(anonymous.get(self.url).status_code, 401)
        self.assertEqual(self.client.post(self.url).status_code, 503)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_boq_runs_once_per_document_and_is_cached(self):
        provider = Fake(boq_answer())
        ai.set_provider(provider)
        first = self.client.post(self.url)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json()['summary']['computed_total'], '265000.00')
        self.assertFalse(first.json()['cached'])
        second = self.client.post(self.url, json={'refresh': True})
        self.assertTrue(second.json()['cached'])
        self.assertEqual(provider.calls, 1)
        self.assertEqual(self.client.get(self.url).json()['summary']['item_count'], 3)

    def test_it_counts_against_the_operators_limits(self):
        ai.set_provider(Fake(boq_answer()))
        from services.api.catalog import connect
        with connect() as db:
            ai.update_settings(db, features={'tender_analysis': False})
        self.assertEqual(self.client.post(self.url).status_code, 503)

    def test_corrigendum_endpoints_refuse_other_notice_types(self):
        ai.set_provider(Fake({'changes': []}))
        self.assertEqual(self.client.post(f'/api/tenders/{self.tender}/corrigendum-reading').status_code, 422)
        self.assertEqual(self.client.get(f'/api/tenders/{self.tender}/corrigendum-reading').status_code, 422)
        self.assertEqual(self.client.get('/api/tenders/nope/corrigenda').status_code, 404)
        self.assertEqual(self.client.get(f'/api/tenders/{self.tender}/corrigenda').status_code, 200)

    def test_corrigendum_is_read_when_the_notice_is_one(self):
        from services.api.catalog import connect
        with connect() as db:
            row = json.loads(db.execute('SELECT data FROM tenders WHERE id=?', (self.tender,)).fetchone()[0])
            db.execute('UPDATE tenders SET data=? WHERE id=?', (json.dumps(row | {'notice_type': 'Corrigendum'}), self.tender))
        self.pages['boq'] = pdf(CORR_PAGES)
        ai.set_provider(Fake({'changes': [{'kind': 'closing_date', 'description': 'Deadline extended', 'was': '20.01.2027', 'now': '05.02.2027',
                                           'page': 1, 'quote': 'extended from 20.01.2027 to 05.02.2027'}]}))
        from services.api import catalog
        catalog.decorated_rows.cache_clear() if hasattr(catalog.decorated_rows, 'cache_clear') else None
        body = self.client.post(f'/api/tenders/{self.tender}/corrigendum-reading')
        self.assertEqual(body.status_code, 200, body.text)
        self.assertEqual(body.json()['changes'][0]['now'], '05.02.2027')
        self.assertEqual(self.client.post(self.url).status_code, 422)  # a corrigendum is not a BOQ source


if __name__ == '__main__':
    unittest.main()
