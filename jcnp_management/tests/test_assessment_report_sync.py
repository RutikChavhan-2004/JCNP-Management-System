"""Scoring/freshness unit tests and rollback-only local integration tests."""
import io
import random
import unittest
from collections import Counter
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import frappe
from jcnp_management import career_report_service as reports
from jcnp_management.services.assessment_question_order import mixed_question_order
from jcnp_management.services.assessment_results import RIASEC_DOMAINS, riasec_results

EXPECTED_SCORES = ([3,4,4,4,2,2,4], [2,3,2,4,2,3,4], [4,2,1,3,4,3,1],
                   [2,4,1,3,2,3,4], [4,4,2,4,2,2,4], [1,1,1,4,4,2,1])


def riasec_items():
    return [frappe._dict(question=f'{domain} original question {i}', domain=domain, score=str(score))
            for domain, values in zip(RIASEC_DOMAINS, EXPECTED_SCORES)
            for i, score in enumerate(values)]


class AssessmentReportUnitTests(unittest.TestCase):
    def test_transport_independent_suppression_restores_nested_flags(self):
        from jcnp_management.services.notification_suppression import suppress_notifications
        with patch.object(frappe, 'flags', frappe._dict(jcnp_suppress_email='previous', jcnp_suppress_whatsapp=False)):
            with self.assertRaises(ValueError):
                with suppress_notifications():
                    with suppress_notifications():
                        self.assertTrue(frappe.flags.jcnp_suppress_email)
                        self.assertTrue(frappe.flags.jcnp_suppress_whatsapp)
                    self.assertTrue(frappe.flags.jcnp_suppress_email)
                    raise ValueError('Local test')
            self.assertEqual(frappe.flags.jcnp_suppress_email, 'previous')
            self.assertFalse(frappe.flags.jcnp_suppress_whatsapp)

    def test_expected_riasec_results_and_order_independence(self):
        rows = riasec_items()
        result = riasec_results(rows)
        self.assertEqual([result[d.lower()+'_average'] for d in RIASEC_DOMAINS], [3.29,2.86,2.57,2.71,3.14,2.0])
        self.assertEqual([result[d.lower()+'_percentage'] for d in RIASEC_DOMAINS], [82.14,71.43,64.29,67.86,78.57,50.0])
        self.assertEqual(result['holland_code'], 'REI')
        self.assertEqual(result['profile_band'], 'High')
        random.Random(42).shuffle(rows)
        self.assertEqual(riasec_results(rows), result)

    def test_wording_only_and_score_changes(self):
        rows = riasec_items()
        result = riasec_results(rows)
        rows[0].question = 'Reworded original question'
        self.assertEqual(riasec_results(rows), result)
        rows[0].score = '1'
        updated = riasec_results(rows)
        self.assertEqual(updated['realistic_average'], 3.0)
        self.assertEqual(updated['holland_code'], 'ERI')

    def test_invalid_completed_score_is_rejected(self):
        for invalid in ('', None, '5', '1.5', 'NaN', True):
            rows = riasec_items()
            rows[0].score = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                riasec_results(rows)

    def test_mixed_order_preserves_every_object_and_counts(self):
        rows = [frappe._dict(name=f'{domain}-{i}', domain=domain) for domain in range(8) for i in range(10)]
        original = [r.name for r in rows]
        outputs = set()
        for seed in range(30):
            ordered = mixed_question_order(rows, random.Random(seed))
            self.assertEqual(sorted(map(id, ordered)), sorted(map(id, rows)))
            self.assertEqual(Counter(r.domain for r in ordered), Counter(r.domain for r in rows))
            self.assertTrue(all(a.domain != b.domain for a,b in zip(ordered, ordered[1:])))
            outputs.add(tuple(r.name for r in ordered))
        self.assertEqual([r.name for r in rows], original)
        self.assertGreater(len(outputs), 1)
        self.assertEqual(len(mixed_question_order(rows[:-1], random.Random(1))), 79)

    def test_historical_and_imported_mi_orders_are_preserved(self):
        from jcnp_management.jcnp_management.doctype.mi_assessment.mi_assessment import MIAssessment
        for status, flags, score in (('Completed', {}, '2'), ('Not Started', {'in_import': True}, None),
                                     ('Not Started', {'in_install': True}, None), ('Not Started', {'in_migrate': True}, None)):
            rows = [frappe._dict(domain='Linguistic', score=score, idx=i) for i in range(1,5)]
            doc = SimpleNamespace(assessment_status=status, assessment_items=rows)
            with patch.object(frappe, 'flags', frappe._dict(flags)):
                MIAssessment.before_insert(doc)
            self.assertIs(doc.assessment_items, rows)

    def test_fingerprint_tracks_content_not_modified_timestamp(self):
        student = frappe._dict(name='LOCAL-ONLY', full_name='Local Test', **{'class': '10'})
        mi = frappe._dict(name='MI-LOCAL', assessment_items=[])
        ri = frappe._dict(name='RI-LOCAL', assessment_items=riasec_items(), **riasec_results(riasec_items()))
        before = reports.assessment_fingerprint(student, mi, ri)
        ri.modified = '2026-01-01'
        self.assertEqual(reports.assessment_fingerprint(student, mi, ri), before)
        ri.assessment_items[0].question = 'Changed wording'
        self.assertNotEqual(reports.assessment_fingerprint(student, mi, ri), before)

    def test_matching_report_is_reused_without_render_or_save(self):
        student = frappe._dict(name='LOCAL', full_name='Test', **{'class': '10'})
        mi = frappe._dict(name='MI', assessment_items=[])
        ri = frappe._dict(name='RI', assessment_items=riasec_items(), **riasec_results(riasec_items()))
        report = frappe._dict(name='REPORT', report_status='Generated', report_pdf='/private/files/test.pdf',
                              assessment_fingerprint=reports.assessment_fingerprint(student, mi, ri))
        with patch.object(frappe, 'db', MagicMock()), patch.object(frappe, 'get_doc', side_effect=[student,report]), \
             patch.object(reports, '_completed_assessment', side_effect=[mi,ri]), patch.object(reports, '_render_report') as render:
            self.assertIs(reports.generate_and_attach_career_report('LOCAL'), report)
            render.assert_not_called()

    def test_normal_completed_draft_trigger_and_incomplete_guard(self):
        doc = frappe._dict(assessment_status='Completed', student='LOCAL', docstatus=0)
        with patch.object(frappe, 'flags', frappe._dict()), patch.object(reports, 'generate_and_attach_career_report') as generate:
            reports.synchronize_completed_assessment_report(doc)
            generate.assert_called_once_with('LOCAL')
            generate.reset_mock()
            doc.assessment_status = 'In Progress'
            reports.synchronize_completed_assessment_report(doc)
            generate.assert_not_called()

    def test_direct_execution_site_guard(self):
        from jcnp_management.services.riasec_historical_apply import check_execution_site
        for site in ('s1.com', 'jcnpblr.frappe.cloud'):
            check_execution_site(site)
        for site in (None, 'test_site', 'test_riasec_ci', 'other.frappe.cloud', '../s1.com'):
            with self.assertRaises(ValueError):
                check_execution_site(site)


class AssessmentReportLocalIntegrationTests(unittest.TestCase):
    def setUp(self):
        # Integration fixtures run on isolated CI sites too. Keep the application
        # allowlist unchanged; its real guard is tested separately above.
        if frappe.local.site not in ('s1.com', 'test_site', 'test_riasec_ci'):
            raise RuntimeError('Assessment correction fixtures require a local or CI test site')
        from jcnp_management.tests.test_assessment_uniqueness import AssessmentUniquenessIntegrationTests
        self.fixture = AssessmentUniquenessIntegrationTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.students = self.fixture.students
        self.pdfs = []
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(reports, 'save_report_pdf', side_effect=self.save_pdf))
        from jcnp_management.services import riasec_correction_admin, riasec_historical_apply
        self.stack.enter_context(patch.object(riasec_historical_apply, 'check_execution_site'))
        self.stack.enter_context(patch.object(riasec_correction_admin, 'check_execution_site'))
        # A fresh CI database has no historical shared question template. Create
        # a separate rollback-only template so the assessment under test is not
        # itself the shared source protected by the correction service.
        student = frappe.get_doc('Student', self.students[0])
        template_student = frappe.get_doc({
            'doctype': 'Student', 'full_name': 'Report Template Dummy',
            'last_name': frappe.generate_hash(length=12), 'class': '10',
            'city': 'Local Test', 'parent_profile': student.parent_profile,
            'email': 'report-template-' + frappe.generate_hash(length=12) + '@example.test',
        }).insert(ignore_permissions=True)
        self.template = self.create_riasec(template_student.name)

    def save_pdf(self, filename, content, *args, **kwargs):
        self.pdfs.append(content)
        return SimpleNamespace(file_url='/private/files/' + filename)

    def create_mi(self, student):
        from jcnp_management.api import populate_assessment_questions
        mi = self.fixture.assessment('MI', student)
        populate_assessment_questions(mi)
        mi.assessment_status = 'Completed'
        mi.completed_on = '2026-09-01 10:00:00'
        for row in mi.assessment_items:
            row.score = '2'
        for field in reports.MI_FIELDS.values():
            mi.set(field, 2.0)
            mi.set(field.replace('_average','_percentage'), 50.0)
        mi.total_score = 2 * len(mi.assessment_items)
        mi.percentage = 50.0
        mi.top_mi_domain = 'Linguistic'
        return mi.insert(ignore_permissions=True)

    def create_riasec(self, student):
        ri = self.fixture.assessment('RIASEC', student)
        ri.assessment_status = 'Completed'
        ri.completed_on = '2026-06-28 21:53:32'
        for row in riasec_items():
            ri.append('assessment_items', dict(row))
        return ri.insert(ignore_permissions=True)

    def report(self, student):
        name = frappe.db.get_value('Career Report', {'student': student}, 'name')
        return frappe.get_doc('Career Report', name)

    def pdf_text(self):
        from pypdf import PdfReader
        return '\n'.join(page.extract_text() for page in PdfReader(io.BytesIO(self.pdfs[-1])).pages)

    def test_completed_draft_score_and_wording_refresh_same_report(self):
        self.create_mi(self.students[0])
        ri = self.create_riasec(self.students[0])
        initial = self.report(self.students[0])
        self.assertEqual(initial.holland_code, 'REI')
        self.assertIn('REI', self.pdf_text())
        before = {k: ri.get(k) for k in ('student','completed_on','started_on','name','docstatus')}
        ri.assessment_items[0].score = '1'
        ri.save(ignore_permissions=True)
        changed = self.report(self.students[0])
        self.assertEqual(changed.name, initial.name)
        self.assertEqual(ri.realistic_average, 3.0)
        self.assertEqual(changed.holland_code, 'ERI')
        self.assertIn('ERI', self.pdf_text())
        self.assertNotEqual(changed.report_pdf, initial.report_pdf)
        self.assertEqual(before, {k: ri.get(k) for k in before})
        results = {k: ri.get(k) for k in riasec_results(ri.assessment_items)}
        ri.assessment_items[0].question = 'Updated wording for local test'
        ri.save(ignore_permissions=True)
        wording = self.report(self.students[0])
        self.assertEqual(wording.name, changed.name)
        self.assertEqual(wording.profile_summary, changed.profile_summary)
        self.assertEqual(wording.holland_code, changed.holland_code)
        self.assertNotEqual(wording.report_pdf, changed.report_pdf)
        self.assertIn('Updated wording for local test', self.pdf_text())
        self.assertEqual(results, {k: ri.get(k) for k in results})
        pdf_count = len(self.pdfs)
        ri.save(ignore_permissions=True)
        self.assertEqual(len(self.pdfs), pdf_count)
        self.assertEqual(frappe.db.count('Career Report', {'student': self.students[0]}), 1)
        self.assertEqual(frappe.db.count('Career Report', {'student': self.students[1]}), 0)
        self.fixture.sendmail.assert_not_called()

    def test_report_failure_rolls_back_assessment_and_report(self):
        self.create_mi(self.students[0])
        ri = self.create_riasec(self.students[0])
        initial = self.report(self.students[0])
        frappe.db.savepoint('report_sync_failure')
        ri.assessment_items[0].score = '1'
        with patch.object(reports, 'build_career_assessment_pdf', side_effect=RuntimeError('Local PDF failure')):
            with self.assertRaisesRegex(RuntimeError, 'Local PDF failure'):
                ri.save(ignore_permissions=True)
        self.fixture.rollback(save_point='report_sync_failure')
        ri.reload()
        current = self.report(self.students[0])
        self.assertEqual(ri.realistic_average, 3.29)
        self.assertEqual(current.report_pdf, initial.report_pdf)
        self.assertEqual(current.report_status, 'Generated')

    def test_mi_start_refresh_resume_and_submission_preserve_question_ids(self):
        from jcnp_management import api
        with patch.object(api, 'get_current_student_id', return_value=self.students[0]):
            start = api.start_mi_assessment()
            first = api.get_mi_assessment()
            items = first['questions']
            self.assertTrue(all(a['domain'] != b['domain'] for a,b in zip(items,items[1:])))
            expected = {q['name']: i % 4 + 1 for i,q in enumerate(items)}
            api.save_mi_answer(items[3]['name'], expected[items[3]['name']])
            api.start_mi_assessment()  # resume
            refreshed = api.get_mi_assessment()
            self.assertEqual([q['name'] for q in refreshed['questions']], [q['name'] for q in items])
            self.assertEqual(refreshed['questions'][3]['score'], expected[items[3]['name']])
            # Submit a new isolated attempt only; answer payload order is reversed.
            api.submit_mi_assessment(start['assessment'], [{'question':q['name'],'score':expected[q['name']]} for q in reversed(items)])
            completed = api.get_mi_assessment()
            self.assertEqual([q['name'] for q in completed['questions']], [q['name'] for q in items])
            self.assertTrue(all(q['score'] == expected[q['name']] for q in completed['questions']))
            doc = frappe.get_doc('MI Assessment', start['assessment'])
            self.assertEqual(doc.docstatus, 0)
            self.assertEqual(doc.total_score, sum(expected.values()))
            for field_label, field in reports.MI_FIELDS.items():
                domain = {'Logical-Mathematical':'Logical Mathematical','Bodily-Kinesthetic':'Bodily Kinesthetic'}.get(field_label,field_label)
                scores = [expected[q['name']] for q in items if q['domain']==domain]
                self.assertEqual(doc.get(field), round(sum(scores)/len(scores),2))
            api.start_mi_assessment()
            self.assertEqual([q['name'] for q in api.get_mi_assessment()['questions']], [q['name'] for q in items])
        with patch.object(api, 'get_current_student_id', return_value=self.students[1]):
            api.start_mi_assessment()
            other = api.get_mi_assessment()['questions']
        self.assertEqual(Counter(q['domain'] for q in other), Counter(q['domain'] for q in items))
        self.assertNotEqual([q['question'] for q in other], [q['question'] for q in items])

    def direct_workbook(self, path, student, duplicate=False, completed='2026-06-28 21:53:32'):
        import json
        from pathlib import Path
        from openpyxl import Workbook
        from jcnp_management.services import riasec_historical_correction
        headers = json.loads(Path(riasec_historical_correction.__file__).with_name('riasec_historical_columns.json').read_text())['headers']
        book = Workbook()
        sheet = book.active
        sheet.title = 'riasec results'
        sheet.append(headers)
        values = [completed, 'local-test@example.test', student] + [v for group in EXPECTED_SCORES for v in group]
        sheet.append(values)
        if duplicate:
            sheet.append(values)
        book.save(path)

    def test_direct_apply_without_dry_run_updates_assessment_and_report(self):
        import json
        import tempfile
        from pathlib import Path
        from jcnp_management.services.riasec_historical_apply import apply_selected
        self.create_mi(self.students[0])
        ri = self.create_riasec(self.students[0])
        ri.assessment_items[0].score = '1'
        ri.save(ignore_permissions=True)
        initial_report = self.report(self.students[0])
        self.assertEqual(initial_report.holland_code, 'ERI')
        ri.reload()  # Compare persisted datetime types, not construction strings.
        before = {k: ri.get(k) for k in ('name', 'student', 'completed_on', 'docstatus')}
        with tempfile.TemporaryDirectory() as tmp:
            source, audit = Path(tmp)/'local-test.xlsx', Path(tmp)/'audit.json'
            self.direct_workbook(source, ri.student)
            result = apply_selected(str(source), ri.name, str(audit))
            self.assertTrue(all(result['checks'].values()))
            self.assertEqual(json.loads(audit.read_text())['mode'], 'direct-apply')
        ri.reload()
        self.assertEqual(ri.holland_code, 'REI')
        current_report = self.report(self.students[0])
        self.assertEqual(current_report.name, initial_report.name)
        self.assertEqual(current_report.holland_code, 'REI')
        self.assertNotEqual(current_report.report_pdf, initial_report.report_pdf)
        self.assertEqual(before, {k: ri.get(k) for k in before})

    def test_direct_apply_refuses_wrong_timestamp_or_duplicate_attempt(self):
        import tempfile
        from pathlib import Path
        from jcnp_management.services.riasec_historical_apply import apply_selected
        from jcnp_management.services.riasec_historical_correction import digest
        ri = self.create_riasec(self.students[0])
        ri.reload()
        before = digest(ri.as_dict())
        for duplicate, completed in ((False, '2026-06-29 21:53:32'), (True, '2026-06-28 21:53:32')):
            with tempfile.TemporaryDirectory() as tmp:
                source, audit = Path(tmp)/'local-test.xlsx', Path(tmp)/'audit.json'
                self.direct_workbook(source, ri.student, duplicate, completed)
                with self.assertRaises(ValueError):
                    apply_selected(str(source), ri.name, str(audit))
                self.assertFalse(audit.exists())
            ri.reload()
            self.assertEqual(digest(ri.as_dict()), before)


if __name__ == '__main__':
    unittest.main()
