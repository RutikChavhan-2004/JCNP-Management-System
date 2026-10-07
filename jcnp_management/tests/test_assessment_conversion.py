"""Pure converter regressions; synthetic question masters, no site access."""
import csv
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from jcnp_management.services.assessment_conversion import (
    DOMAINS, TEXT_FIELDS, convert, csv_columns, load_local_site_context, read_raw, write_outputs,
)


class ConversionTests(unittest.TestCase):
    def setUp(self):
        self.masters = {kind: [{'id': f'{kind}-{i}', 'text': f'{kind} question {i}.', 'domain': domain}
            for i, domain in enumerate(domains)] for kind, domains in DOMAINS.items()}
        self.rows = [{'student': 'TEST-STUDENT', 'assessment_type': kind, 'question': q['text'], 'score': 4,
                      'started_on': '2026-09-01 09:00:00', 'completed_on': '2026-09-01 10:00:00'}
                     for kind, bank in self.masters.items() for q in bank]

    def conversion(self):
        return convert(self.rows, self.masters, {'TEST-STUDENT'})

    def codes(self):
        out, report = self.conversion()
        self.assertFalse(report['valid'])
        self.assertFalse(out['MI'])
        self.assertFalse(out['RIASEC'])
        return {e['code'] for e in report['errors']}

    def test_complete_ties_and_timestamps(self):
        out, report = self.conversion()
        self.assertTrue(report['valid'], report)
        self.assertEqual(out['MI'][0]['top_mi_domain'], 'Linguistic')
        self.assertEqual(out['RIASEC'][0]['holland_code'], 'RIA')
        self.assertEqual(out['MI'][0]['profile_band'], 'High')
        self.assertEqual(out['MI'][0]['percentage'], 100)
        self.assertEqual(out['MI'][0]['completed_on'], '2026-09-01 10:00:00')
        self.assertEqual(out['MI'][0]['started_on'], '2026-09-01 09:00:00')
        self.assertNotIn('student', out['MI'][1])
        self.assertEqual(len(out['MI']), 8)

    def test_domain_means_and_percentages_before_rounding(self):
        for i in (8, 9):
            self.masters['MI'].append({'id': str(i), 'text': f'Extra {i}', 'domain': 'Linguistic'})
            self.rows.append({'student': 'TEST-STUDENT', 'assessment_type': 'MI', 'question': f'Extra {i}', 'score': 1})
        self.rows[0]['score'] = 2
        out, report = self.conversion()
        self.assertTrue(report['valid'])
        self.assertEqual(out['MI'][0]['linguistic_average'], 1.33)
        self.assertEqual(out['MI'][0]['linguistic_percentage'], 33.33)

    def test_normalizes_case_whitespace_only(self):
        self.rows[0]['question'] = '  MI\tQUESTION\n0.  '
        self.assertTrue(self.conversion()[1]['valid'])
        self.rows[0]['question'] = 'MI question 0'
        self.assertIn('unmatched_question', self.codes())

    def test_duplicate_source(self):
        self.rows.append(dict(self.rows[0]))
        self.assertIn('duplicate_response', self.codes())

    def test_ambiguous_master_even_same_domain(self):
        self.masters['MI'].append({**self.masters['MI'][0], 'id': 'DUPLICATE'})
        self.assertIn('ambiguous_question', self.codes())
        self.assertIn('ambiguous_response', self.codes())

    def test_missing_domains_and_questions(self):
        self.rows.pop(0)
        self.assertIn('missing_domains', self.codes())
        self.assertIn('incomplete_assessment', self.codes())

    def test_incomplete_with_every_domain_present(self):
        self.masters['MI'].append({'id': 'SECOND', 'text': 'Another question', 'domain': 'Linguistic'})
        self.assertIn('incomplete_assessment', self.codes())
        self.assertNotIn('missing_domains', self.codes())

    def test_invalid_scores(self):
        for value in [0, 5, -1, 2.5, '', None, 'NaN', 'Infinity', 'Agree', True]:
            with self.subTest(value=value):
                self.rows[0]['score'] = value
                self.assertIn('invalid_score', self.codes())

    def test_unknown_student_and_type(self):
        self.rows[0]['student'] = 'UNKNOWN'
        self.assertIn('unknown_student', self.codes())
        self.rows[0]['assessment_type'] = 'MBTI'
        self.assertIn('invalid_assessment_type', self.codes())

    def test_existing_assessment_blocks_insert(self):
        out, report = convert(self.rows, self.masters, {'TEST-STUDENT'}, {('TEST-STUDENT', 'MI')})
        self.assertFalse(report['valid'])
        self.assertIn('existing_assessment', {e['code'] for e in report['errors']})
        self.assertFalse(out['RIASEC'])

    def test_bands_and_decimal_numeric_strings(self):
        for score, band in [('1.0', 'Emerging'), ('2.0', 'Moderate'), ('3.0', 'High')]:
            for row in self.rows:
                row['score'] = score
            out, report = self.conversion()
            self.assertTrue(report['valid'])
            for kind in DOMAINS:
                self.assertEqual(out[kind][0]['profile_band'], band)
                field = next(iter(DOMAINS[kind].values()))
                self.assertEqual(out[kind][0][field + '_percentage'], float(score) * 25)

    def test_conflicting_or_invalid_timestamps(self):
        self.rows[1]['completed_on'] = '2026-09-02'
        self.assertIn('conflicting_timestamps', self.codes())
        self.rows[1]['completed_on'] = '09/02/2026'
        self.assertIn('invalid_timestamp', self.codes())
        self.rows[1]['completed_on'] = '2026-09-01T10:00:00+05:30'
        self.assertIn('invalid_timestamp', self.codes())

    def test_no_invented_dates_and_reversed_dates(self):
        for row in self.rows:
            row.pop('completed_on')
            row.pop('started_on')
        out, report = self.conversion()
        self.assertTrue(report['valid'])
        self.assertEqual(out['MI'][0]['completed_on'], '')
        self.rows[0].update(started_on='2026-09-03', completed_on='2026-09-01')
        self.assertIn('invalid_time_order', self.codes())

    def test_stable_ids_and_separate_students(self):
        first = self.conversion()[0]['MI'][0]['name']
        self.rows.reverse()
        self.assertEqual(self.conversion()[0]['MI'][0]['name'], first)
        more = [{**r, 'student': 'SECOND'} for r in self.rows]
        out, report = convert(self.rows + more, self.masters, {'TEST-STUDENT', 'SECOND'})
        self.assertTrue(report['valid'])
        self.assertEqual(len(report['assessments']), 4)
        self.assertEqual(len({r['name'] for r in out['MI'] if 'name' in r}), 2)

    def test_csv_and_excel_reading_and_fail_closed_outputs(self):
        from openpyxl import Workbook
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'raw.csv'
            with path.open('w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=list(self.rows[0]))
                writer.writeheader()
                writer.writerows(self.rows)
            self.assertEqual(len(read_raw(path)), len(self.rows))
            book = Workbook()
            sheet = book.active
            sheet.append(['student','assessment_type','question','answer'])
            sheet.append(['TEST-STUDENT','MI','MI question 0.',2])
            xlsx = Path(tmp) / 'raw.xlsx'
            book.save(xlsx)
            self.assertEqual(read_raw(xlsx)[0]['score'], 2)
            sheet['D2'] = '=1+1'
            book.save(xlsx)
            with self.assertRaisesRegex(ValueError, 'Formula'):
                read_raw(xlsx)
            out, report = self.conversion()
            dest = Path(tmp) / 'out'
            write_outputs(dest, out, report)
            with (dest / 'mi_assessment.csv').open(encoding='utf-8-sig') as f:
                self.assertEqual(next(csv.reader(f)), csv_columns('MI'))
            with self.assertRaises(FileExistsError):
                write_outputs(dest, out, report)
            self.rows.pop(0)
            out, report = self.conversion()
            rejected = Path(tmp) / 'rejected'
            write_outputs(rejected, out, report)
            self.assertEqual([p.name for p in rejected.iterdir()], ['validation_report.json'])

    def test_rejects_ambiguous_input_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'bad.csv'
            for header in ['student,assessment_type,question,score,score',
                           'student,assessment_type,question,score,answer',
                           'student,assessment_type,question,domain,score']:
                p.write_text(header + '\nTEST,MI,Q,1,1\n')
                with self.assertRaises(ValueError):
                    read_raw(p)


class SiteSelectionTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        import frappe
        self.frappe = frappe
        self.local = SimpleNamespace(site='test_site')
        self.conf = frappe._dict(db_host='localhost')
        self.stack.enter_context(patch.object(frappe, 'local', self.local))
        self.stack.enter_context(patch.object(frappe, 'conf', self.conf))
        self.db = self.stack.enter_context(patch.object(frappe, 'db', MagicMock()))
        self.db.exists.side_effect = lambda doctype, value: doctype == 'Student'
        self.stack.enter_context(patch.object(frappe, 'get_meta', return_value=SimpleNamespace(has_field=lambda name: True)))
        self.get_all = self.stack.enter_context(patch.object(frappe, 'get_all', side_effect=self.master_records))

    def master_records(self, doctype, **kwargs):
        kind = 'MI' if doctype.startswith('MI ') else 'RIASEC'
        if doctype.endswith('Assessment'):
            return ['CI-MASTER-' + kind]
        return [{'name': f'{kind}-{i}', TEXT_FIELDS[kind]: f'{kind} question {i}.', 'domain': domain}
                for i, domain in enumerate(DOMAINS[kind])]

    def test_initialized_ci_and_other_local_site_names_are_supported(self):
        for site in ('test_site', 's1.com', 'another-local.test'):
            with self.subTest(site=site):
                self.local.site = site
                masters, students, existing = load_local_site_context([{'student': 'TEST-STUDENT'}])
                self.assertEqual(students, {'TEST-STUDENT'})
                self.assertFalse(existing)
                self.assertEqual(len(masters['MI']), 8)
                self.assertEqual(len(masters['RIASEC']), 6)

    def test_uninitialized_site_is_rejected_before_queries(self):
        self.local.site = None
        with self.assertRaisesRegex(ValueError, 'initialized Frappe site'):
            load_local_site_context([{'student': 'TEST-STUDENT'}])
        self.get_all.assert_not_called()
        self.db.exists.assert_not_called()

    def test_remote_database_guard_is_preserved(self):
        self.conf.db_host = 'remote-db.example.test'
        with self.assertRaisesRegex(ValueError, 'local database connection'):
            load_local_site_context([{'student': 'TEST-STUDENT'}])
        self.get_all.assert_not_called()
        self.db.exists.assert_not_called()

    def test_student_and_existing_assessment_checks_are_preserved(self):
        self.db.exists.side_effect = lambda doctype, value: (
            value == 'KNOWN' if doctype == 'Student' else value['student'] == 'KNOWN'
        )
        _, students, existing = load_local_site_context([{'student': 'KNOWN'}, {'student': 'UNKNOWN'}])
        self.assertEqual(students, {'KNOWN'})
        self.assertEqual(existing, {('KNOWN', 'MI'), ('KNOWN', 'RIASEC')})


class ConverterCliSiteTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[2] / 'tools' / 'convert_assessments.py'
        spec = importlib.util.spec_from_file_location('assessment_converter_cli_test', path)
        self.cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.cli)

    def test_site_omission_is_rejected_before_file_or_database_access(self):
        self.reject_arguments(['--input', 'dummy.csv', '--output-dir', 'unused'], 'required: --site')

    def test_empty_site_is_rejected_before_file_or_database_access(self):
        for site in ('', '   '):
            with self.subTest(site=site):
                self.reject_arguments(['--site', site, '--input', 'dummy.csv', '--output-dir', 'unused'], '--site must not be empty')

    def reject_arguments(self, arguments, message):
        import frappe
        errors = io.StringIO()
        with patch.object(sys, 'argv', ['convert_assessments.py', *arguments]), \
             patch.object(self.cli, 'read_raw') as read, patch.object(frappe, 'init') as init, \
             redirect_stderr(errors), self.assertRaises(SystemExit) as failure:
            self.cli.main()
        self.assertEqual(failure.exception.code, 2)
        self.assertIn(message, errors.getvalue())
        read.assert_not_called()
        init.assert_not_called()

    def test_explicit_ci_site_is_used_and_recorded_without_writes_to_database(self):
        import frappe
        fixture = ConversionTests()
        fixture.setUp()
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'output'
            db = MagicMock()
            with patch.object(sys, 'argv', ['convert_assessments.py', '--site', 'test_site', '--input', 'dummy.csv', '--output-dir', str(output)]), \
                 patch.object(self.cli, 'read_raw', return_value=fixture.rows), \
                 patch.object(self.cli, 'load_local_site_context', return_value=(fixture.masters, {'TEST-STUDENT'}, set())), \
                 patch.object(self.cli.os, 'chdir'), patch.object(frappe, 'init') as init, \
                 patch.object(frappe, 'connect'), patch.object(frappe, 'destroy'), \
                 patch.object(frappe, 'conf', frappe._dict(db_host='localhost')), patch.object(frappe, 'db', db):
                self.assertEqual(self.cli.main(), 0)
            self.assertEqual(init.call_args.kwargs['site'], 'test_site')
            report = json.loads((output / 'validation_report.json').read_text())
            self.assertEqual(report['site'], 'test_site')
            self.assertTrue(report['valid'])
            db.rollback.assert_called_once()
            db.commit.assert_not_called()
            db.set_value.assert_not_called()


if __name__ == '__main__':
    unittest.main()
