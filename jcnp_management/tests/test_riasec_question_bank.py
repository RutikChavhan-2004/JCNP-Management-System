"""Original Excel bank and saved-attempt stability regressions."""
import unittest
import json
from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch

import frappe

from jcnp_management.services.riasec_question_bank import original_questions
from jcnp_management.tests import test_assessment_report_sync as report_fixtures


class OriginalQuestionBankTests(unittest.TestCase):
    def test_original_bank_has_42_unique_questions_and_seven_per_domain(self):
        questions = original_questions()
        self.assertEqual(len(questions), 42)
        self.assertEqual(len({q['question'] for q in questions}), 42)
        self.assertEqual(set(Counter(q['domain'] for q in questions).values()), {7})
        self.assertEqual(len({q['domain'] for q in questions}), 6)
        self.assertEqual(questions[0], {
            'question': 'Build or repair something with your hands (furniture, electronics, machines)',
            'domain': 'Realistic',
        })
        self.assertTrue(all(set(q) == {'question', 'domain'} for q in questions))

    def test_fixture_contains_only_questions_without_saved_student_data(self):
        from pathlib import Path
        from jcnp_management.services import riasec_question_bank
        fixture = Path(riasec_question_bank.__file__).parents[1] / 'fixtures' / 'riasec_assessment_item.json'
        rows = json.loads(fixture.read_text())
        self.assertEqual(len(rows), 42)
        self.assertTrue(all(set(row) == {'doctype', 'domain', 'question', 'name', 'parent', 'parenttype', 'parentfield'} for row in rows))
        self.assertTrue(all(row['doctype'] == 'RIASEC Assessment Item' for row in rows))
        self.assertEqual(len({row['name'] for row in rows}), 42)
        self.assertTrue(all(row['name'].startswith('jcnp-riasec-bank-') for row in rows))
        self.assertTrue(all(row['parent'] == 'JCNP-RIASEC-QUESTION-BANK' for row in rows))
        self.assertTrue(all(row['parenttype'] == 'RIASEC Assessment' and row['parentfield'] == 'assessment_items' for row in rows))

    def test_riasec_population_uses_original_bank_without_database_templates(self):
        from jcnp_management.api import populate_assessment_questions
        doc = SimpleNamespace(doctype='RIASEC Assessment', assessment_items=[])
        doc.append = lambda field, row: doc.assessment_items.append(row)
        with patch.object(frappe, 'get_all') as templates:
            self.assertEqual(populate_assessment_questions(doc), 42)
            templates.assert_not_called()
        self.assertEqual(doc.assessment_items, original_questions())

    def test_saved_questions_and_answers_are_never_replaced(self):
        from jcnp_management.api import populate_assessment_questions
        row = {'question': 'Previous saved question', 'domain': 'Social', 'score': '4', 'name': 'saved-child'}
        doc = SimpleNamespace(doctype='RIASEC Assessment', assessment_items=[row])
        with patch.object(frappe, 'get_all') as templates:
            self.assertEqual(populate_assessment_questions(doc), 1)
            templates.assert_not_called()
        self.assertIs(doc.assessment_items[0], row)
        self.assertEqual(row['score'], '4')


class OriginalQuestionBankIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = report_fixtures.AssessmentReportLocalIntegrationTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()

    def test_native_fixture_import_is_repeatable_and_preserves_assessments(self):
        from frappe.core.doctype.data_import.data_import import import_doc
        from jcnp_management.services.riasec_historical_correction import digest
        tables = ('RIASEC Assessment', 'MI Assessment', 'Student', 'Career Report')
        def snapshot():
            return {t: digest(frappe.db.sql(f'SELECT * FROM `tab{t}` ORDER BY name', as_dict=True)) for t in tables}
        before = snapshot()
        path = frappe.get_app_path('jcnp_management', 'fixtures', 'riasec_assessment_item.json')
        with open(path, encoding='utf-8') as stream:
            bank = json.load(stream)
        with patch.object(frappe, 'flags', frappe._dict(frappe.flags, in_fixtures=True)):
            for _ in range(2):
                import_doc(path, sort=True)
                self.assertEqual(snapshot(), before)
                rows = frappe.get_all('RIASEC Assessment Item', filters={'parent': 'JCNP-RIASEC-QUESTION-BANK'},
                                      fields=['name', 'question', 'domain'], order_by='name')
                expected = [{k: row[k] for k in ('name', 'question', 'domain')} for row in bank]
                self.assertEqual(rows, sorted(expected, key=lambda row: row['name']))

    def test_new_attempt_uses_original_questions_and_resume_keeps_saved_answers(self):
        from jcnp_management import api
        with patch.object(api, 'get_current_student_id', return_value=self.fixture.students[0]):
            started = api.start_riasec_assessment()
            first = api.get_riasec_assessment()['questions']
            self.assertEqual([{'question': q['question'], 'domain': q['domain']} for q in first], original_questions())
            doc = frappe.get_doc('RIASEC Assessment', started['assessment'])
            doc.assessment_items[0].score = '4'
            doc.save(ignore_permissions=True)
            api.start_riasec_assessment()
            resumed = api.get_riasec_assessment()['questions']
        self.assertEqual([q['name'] for q in first], [q['name'] for q in resumed])
        self.assertEqual(resumed[0]['score'], 4)
        self.assertEqual([q['question'] for q in first], [q['question'] for q in resumed])
