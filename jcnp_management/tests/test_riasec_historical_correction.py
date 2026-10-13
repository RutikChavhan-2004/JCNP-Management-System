"""Offline safety tests; no site, network, or database is used."""
import ast
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook
from jcnp_management.services import riasec_historical_correction as correction


class HistoricalCorrectionTests(unittest.TestCase):
    def setUp(self):
        self.headers = json.loads(Path(correction.__file__).with_name('riasec_historical_columns.json').read_text())['headers']
        self.items = [{'question': self.headers[i + 3], 'domain': correction.DOMAINS[i // 7],
                       'score': str(i % 4 + 1)} for i in range(42)]

    def workbook(self, path, rows, headers=None):
        book = Workbook()
        sheet = book.active
        sheet.title = 'riasec results'
        sheet.append(headers or self.headers)
        for row in rows:
            sheet.append(row)
        book.save(path)

    def test_original_column_mapping_and_answers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.xlsx'
            self.workbook(path, [['2026-06-28 21:53:32', 'local@example.test', 'Student-0006'] + [int(i['score']) for i in self.items]])
            attempts, duplicates = correction.read_workbook(path)
            self.assertEqual(attempts[0]['items'], self.items)
            self.assertEqual(attempts[0]['excel_row'], 2)
            self.assertEqual(duplicates, {})

    def test_column_reordering_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.xlsx'
            headers = self.headers.copy()
            headers[3], headers[4] = headers[4], headers[3]
            self.workbook(path, [], headers)
            with self.assertRaisesRegex(ValueError, 'columns differ'):
                correction.read_workbook(path)

    def test_formula_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.xlsx'
            self.workbook(path, [['2026-06-28 21:53:32', 'local@example.test', 'Student-0006', '=1+2'] + [1] * 41])
            with self.assertRaisesRegex(ValueError, 'formula'):
                correction.read_workbook(path)

    def test_invalid_scores_and_domain_counts_are_rejected(self):
        for value in (None, True, 0, 5, 2.5, 'NaN', 'Infinity', 'text'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                correction.score(value)
        with self.assertRaises(ValueError):
            correction.calculate_results(self.items[:-1])
        invalid = [dict(i) for i in self.items]
        invalid[0]['domain'] = 'Social'
        with self.assertRaises(ValueError):
            correction.calculate_results(invalid)

    def test_unique_attempt_matching_and_explicit_dummy_override(self):
        attempts = [{'student': 'Student-0006', 'completed_on': '2026-06-28 21:53:32', 'excel_row': 5}]
        self.assertEqual(correction.select_attempt(attempts, 'Student-0006', '2026-06-28 21:53:32'), attempts[0])
        with self.assertRaises(ValueError):
            correction.select_attempt(attempts, 'Student-0006', '2026-09-01 10:30:00')
        self.assertEqual(correction.select_attempt(attempts, 'Student-0006', '2026-09-01 10:30:00', 5, True), attempts[0])
        for student, row in (('Student-0006', None), ('Student-9999', 5), ('Student-0006', 6)):
            with self.assertRaises(ValueError):
                correction.select_attempt(attempts, student, '2026-09-01 10:30:00', row, True)
        with self.assertRaises(ValueError):
            correction.select_attempt(attempts * 2, 'Student-0006', '2026-06-28 21:53:32')
        other = dict(attempts[0], completed_on='2026-07-01 10:00:00', excel_row=6)
        self.assertEqual(correction.select_attempt(attempts + [other], 'Student-0006', other['completed_on']), other)

    def test_effective_application_calculations_match(self):
        # The API defines submit_riasec_assessment twice; Python uses the last one.
        # Execute ONLY its pure calculation statements, excluding all API writes.
        api_path = Path(correction.__file__).parents[1] / 'api.py'
        tree = ast.parse(api_path.read_text())
        function = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'submit_riasec_assessment'][-1]
        start = next(i for i, n in enumerate(function.body) if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == 'domain_averages' for t in n.targets))
        stop = next(i for i, n in enumerate(function.body[start:], start)
                    if isinstance(n, ast.Assign) and any(isinstance(t, ast.Attribute)
                        and t.attr == 'assessment_status' for t in n.targets))
        block = ast.Module(body=function.body[start:stop], type_ignores=[])
        code = compile(ast.fix_missing_locations(block), str(api_path), 'exec')
        scenarios = [self.items] + [[dict(item, score=str(s)) for item in self.items] for s in (1, 2, 3, 4)]
        for items in scenarios:
            context = {'domain_scores': {d: [int(i['score']) for i in items if i['domain'] == d] for d in correction.DOMAINS}}
            exec(code, context)
            result = correction.calculate_results(items)
            for domain in correction.DOMAINS:
                self.assertEqual(result[f'{domain.lower()}_average'], context['domain_averages'][domain])
                self.assertEqual(result[f'{domain.lower()}_percentage'], context['domain_percentages'][domain])
            for field in ('holland_code', 'top_riasec_domain', 'second_riasec_domain', 'third_riasec_domain', 'profile_band'):
                self.assertEqual(result[field], context[field])

    def test_cloud_site_rejected_before_frappe_init(self):
        tool_path = Path(correction.__file__).parents[2] / 'tools' / 'correct_riasec_historical.py'
        spec = importlib.util.spec_from_file_location('historical_tool', tool_path)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        for site in ('jcnpblr.frappe.cloud', '../s1.com', 'other.local', ''):
            with self.assertRaisesRegex(ValueError, 'Only the local'):
                tool.check_site(site)
        tool.check_site('s1.com')

    def test_frappe_child_initialization_cannot_mutate_audited_source(self):
        tool_path = Path(correction.__file__).parents[2] / 'tools' / 'correct_riasec_historical.py'
        spec = importlib.util.spec_from_file_location('historical_tool', tool_path)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)

        class Document:
            def set(self, field, value):
                self.items = value

            def append(self, field, value):
                value['doctype'] = 'RIASEC Assessment Item'  # Native Frappe behavior.
                self.items.append(value)

            def update(self, results):
                self.results = results

        before = correction.digest(self.items)
        doc = Document()
        tool.replace_items(doc, self.items, correction.calculate_results(self.items))
        self.assertEqual(correction.digest(self.items), before)
        self.assertEqual(len(doc.items), 42)
        self.assertTrue(all('doctype' not in item for item in self.items))

    def reconciliation_tool(self):
        path = Path(correction.__file__).parents[2] / 'tools' / 'reconcile_riasec_export.py'
        spec = importlib.util.spec_from_file_location('reconciliation_tool', path)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        return tool

    def test_shared_question_template_cannot_be_corrected(self):
        from types import SimpleNamespace
        path = Path(correction.__file__).parents[2] / 'tools' / 'correct_riasec_historical.py'
        spec = importlib.util.spec_from_file_location('historical_tool', path)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        frappe = SimpleNamespace(get_all=lambda *args, **kwargs: ['EMPTY', 'SHARED', 'DUMMY'],
                                 get_doc=lambda doctype, name: SimpleNamespace(assessment_items=[] if name == 'EMPTY' else [1]))
        with self.assertRaisesRegex(ValueError, 'shared question template'):
            tool.protect_effective_template(frappe, 'SHARED')
        self.assertEqual(tool.protect_effective_template(frappe, 'DUMMY'), 'SHARED')

    def test_offline_reconciliation_never_matches_by_row_position(self):
        attempt = {'student': 'Test-Only', 'completed_on': '2026-01-01 12:00:00',
                   'excel_row': 2, 'items': self.items}
        record = {'name': 'TEST-ASSESSMENT', 'student': attempt['student'], 'completed_on': attempt['completed_on'],
                  'assessment_items': list(reversed(self.items)), 'docstatus': 0, 'assessment_status': 'Completed',
                  **correction.calculate_results(self.items)}
        tool = self.reconciliation_tool()
        report = tool.reconcile([record], [attempt])
        self.assertEqual(report['summary'], {'already_correct': 1})
        record['assessment_items'] = [dict(item) for item in self.items]
        record['assessment_items'][0]['score'] = '4'
        self.assertEqual(tool.reconcile([record], [attempt])['summary'], {'mismatch': 1})
        record['completed_on'] = '2026-01-02 12:00:00'
        report = tool.reconcile([record], [attempt])
        self.assertEqual(report['summary'], {'unmatched': 1})
        self.assertEqual(len(report['excel_attempts_not_matched']), 1)

    def test_offline_reconciliation_blocks_duplicate_and_submitted_records(self):
        attempt = {'student': 'Test-Only', 'completed_on': '2026-01-01 12:00:00',
                   'excel_row': 2, 'items': self.items}
        record = {'name': 'TEST-ASSESSMENT', 'student': attempt['student'], 'completed_on': attempt['completed_on'],
                  'assessment_items': self.items, 'docstatus': 1, 'assessment_status': 'Completed',
                  **correction.calculate_results(self.items)}
        tool = self.reconciliation_tool()
        self.assertEqual(tool.reconcile([record], [attempt])['summary'], {'blocked_document_status': 1})
        self.assertEqual(tool.reconcile([record], [attempt, dict(attempt, excel_row=3)])['summary'], {'ambiguous': 1})
        self.assertEqual(tool.reconcile([record, dict(record, name='OTHER')], [attempt])['summary'], {'ambiguous': 2})
        record['student'] = None
        self.assertEqual(tool.reconcile([record], [attempt])['summary'], {'invalid_identity': 1})
        with self.assertRaises(ValueError):
            tool.reconcile([record, record], [attempt])


if __name__ == '__main__':
    unittest.main()
