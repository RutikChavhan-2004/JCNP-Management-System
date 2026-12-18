"""Destination Student reference validation without creating any database records."""

import csv
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import frappe

from jcnp_management.services.assessment_conversion import (
    DOMAINS, TEXT_FIELDS, read_student_reference,
)


class StudentReferenceTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.tmp = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        root = Path(__file__).resolve().parents[1]
        self.masters = {
            kind: json.loads((root / 'fixtures' / (kind.lower() + '_assessment_item.json')).read_text())
            for kind in DOMAINS
        }
        self.rows = [
            {'student': 'LIVE-ONLY-0001', 'assessment_type': kind, 'question': q[TEXT_FIELDS[kind]], 'score': 3}
            for kind, bank in self.masters.items() for q in bank
        ]
        path = root.parent / 'tools' / 'convert_assessments.py'
        spec = importlib.util.spec_from_file_location('student_reference_cli_test', path)
        self.cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.cli)
        self.db = MagicMock()
        self.db.exists.return_value = False
        self.stack.enter_context(patch.object(frappe, 'local', SimpleNamespace(site='s1.com')))
        self.stack.enter_context(patch.object(frappe, 'conf', frappe._dict(db_host='localhost')))
        self.stack.enter_context(patch.object(frappe, 'db', self.db))
        self.stack.enter_context(patch.object(frappe, 'get_meta', return_value=SimpleNamespace(has_field=lambda name: True)))
        self.get_all = self.stack.enter_context(patch.object(frappe, 'get_all', side_effect=self.master_records))
        self.init = self.stack.enter_context(patch.object(frappe, 'init'))
        self.stack.enter_context(patch.object(frappe, 'connect'))
        self.stack.enter_context(patch.object(frappe, 'destroy'))
        self.stack.enter_context(patch.object(self.cli.os, 'chdir'))

    def master_records(self, doctype, **kwargs):
        kind = 'MI' if doctype.startswith('MI ') else 'RIASEC'
        if doctype.endswith('Assessment'):
            return ['LOCAL-MASTER-' + kind]
        return self.masters[kind]

    def reference(self, content='student,full_name\nLIVE-ONLY-0001,Example\n'):
        path = self.tmp / 'students.csv'
        path.write_text(content, encoding='utf-8-sig')
        return path

    def run_cli(self, reference=None, historical=False):
        source = self.tmp / 'raw.csv'
        with source.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=['student', 'assessment_type', 'question', 'score'])
            writer.writeheader()
            writer.writerows(self.rows)
        output = self.tmp / ('output-' + str(len(list(self.tmp.glob('output-*')))))
        args = ['converter', '--site', 's1.com', '--input', str(source), '--output-dir', str(output)]
        if reference is not None:
            args += ['--student-reference-file', str(reference)]
        if historical:
            args.append('--allow-historical-mi-79')
        with patch.object(sys, 'argv', args), redirect_stdout(io.StringIO()):
            result = self.cli.main()
        report = json.loads((output / 'validation_report.json').read_text())
        self.db.commit.assert_not_called()
        self.db.set_value.assert_not_called()
        return result, report, output

    def test_valid_reference_csv_preserves_exact_ids_and_accepts_extra_columns(self):
        self.assertEqual(read_student_reference(self.reference('student,name\n0001,A\nStudent-CASE,B\n')), {'0001', 'Student-CASE'})

    def test_missing_or_nonexact_student_column(self):
        for content in ('name\nLIVE-ONLY-0001\n', 'Student\nLIVE-ONLY-0001\n', ' student\nLIVE-ONLY-0001\n'):
            with self.subTest(content=content):
                result, report, output = self.run_cli(self.reference(content))
                self.assertEqual(result, 1)
                self.assertEqual(report['errors'][0]['code'], 'invalid_student_reference')
                self.assertEqual([p.name for p in output.iterdir()], ['validation_report.json'])
        self.init.assert_not_called()
        self.db.exists.assert_not_called()

    def test_empty_reference_csv(self):
        for content in ('', 'student\n'):
            with self.subTest(content=content):
                self.assertEqual(self.run_cli(self.reference(content))[0], 1)
        self.init.assert_not_called()

    def test_blank_padded_duplicate_headers_and_malformed_rows_are_rejected(self):
        for content in ('student,name\n,A\n', 'student\n LIVE-ONLY-0001\n',
                        'student,student\nA,B\n', 'student\nA,unexpected\n'):
            with self.subTest(content=content), self.assertRaises(ValueError):
                read_student_reference(self.reference(content))

    def test_missing_reference_file_is_reported_before_site_access(self):
        result, report, _ = self.run_cli(self.tmp / 'missing.csv')
        self.assertEqual(result, 1)
        self.assertEqual(report['errors'][0]['code'], 'invalid_student_reference')
        self.init.assert_not_called()

    def test_live_only_student_passes_without_local_student_or_duplicate_queries(self):
        reference = self.reference()
        result, report, output = self.run_cli(reference)
        self.assertEqual(result, 0, report)
        self.db.exists.assert_not_called()
        self.db.rollback.assert_called_once()
        self.assertEqual(report['student_validation_source'], str(reference.resolve()))
        self.assertEqual(report['student_reference_count'], 1)
        self.assertIs(report['destination_existing_assessments_checked'], False)
        self.assertEqual([a['response_count'] for a in report['assessments']], [80, 42])
        self.assertTrue((output / 'mi_assessment.csv').exists())
        self.assertTrue((output / 'riasec_assessment.csv').exists())

    def test_unknown_student_fails_without_partial_csvs_even_if_known_locally(self):
        self.db.exists.return_value = True
        self.rows.append({**self.rows[0], 'student': 'UNKNOWN'})
        result, report, output = self.run_cli(self.reference())
        self.assertEqual(result, 1)
        self.assertIn('unknown_student', {e['code'] for e in report['errors']})
        self.assertEqual([p.name for p in output.iterdir()], ['validation_report.json'])
        self.db.exists.assert_not_called()

    def test_normal_local_mode_keeps_student_and_existing_assessment_checks(self):
        result, report, _ = self.run_cli()
        self.assertEqual(result, 1)
        self.assertIn('unknown_student', {e['code'] for e in report['errors']})
        self.assertNotIn('student_validation_source', report)
        self.db.exists.side_effect = lambda doctype, value: doctype == 'Student'
        result, report, _ = self.run_cli()
        self.assertEqual(result, 0, report)
        self.db.exists.assert_any_call('MI Assessment', {'student': 'LIVE-ONLY-0001'})
        self.db.exists.assert_any_call('RIASEC Assessment', {'student': 'LIVE-ONLY-0001'})
        self.db.exists.return_value = True
        self.db.exists.side_effect = None
        result, report, _ = self.run_cli()
        self.assertEqual(result, 1)
        self.assertIn('existing_assessment', {e['code'] for e in report['errors']})

    def test_historical_mi_79_requires_explicit_mode_with_student_reference(self):
        missing = 'I enjoy observing and learning about plants, animals, and the natural world.'
        self.rows = [r for r in self.rows if r['question'] != missing]
        self.assertEqual(len(self.rows), 79 + 42)
        reference = self.reference()
        result, report, _ = self.run_cli(reference)
        self.assertEqual(result, 1)
        self.assertIn('incomplete_assessment', {e['code'] for e in report['errors']})
        result, report, _ = self.run_cli(reference, historical=True)
        self.assertEqual(result, 0, report)
        self.assertTrue(report['historical_mi_79_mode'])
        self.assertEqual([a['response_count'] for a in report['assessments']], [79, 42])
        self.db.exists.assert_not_called()

    def test_historical_mode_does_not_accept_another_missing_mi_question(self):
        self.rows.pop(0)
        result, report, _ = self.run_cli(self.reference(), historical=True)
        self.assertEqual(result, 1)
        self.assertIn('incomplete_assessment', {e['code'] for e in report['errors']})

    def test_riasec_still_requires_all_42_exact_questions_in_historical_reference_mode(self):
        for change in ('missing', 'changed'):
            with self.subTest(change=change):
                row = next(r for r in self.rows if r['assessment_type'] == 'RIASEC')
                if change == 'missing':
                    self.rows.remove(row)
                else:
                    row['question'] += ' altered'
                result, report, _ = self.run_cli(self.reference(), historical=True)
                self.assertEqual(result, 1)
                self.assertIn('incomplete_assessment', {e['code'] for e in report['errors']})
                if change == 'changed':
                    self.assertIn('unmatched_question', {e['code'] for e in report['errors']})

    def test_full_52_student_historical_batch(self):
        missing = 'I enjoy observing and learning about plants, animals, and the natural world.'
        template = [r for r in self.rows if r['question'] != missing]
        students = [f'LIVE-ONLY-{i:04}' for i in range(1, 53)]
        self.rows = [{**r, 'student': student} for student in students for r in template]
        result, report, output = self.run_cli(self.reference('student\n' + '\n'.join(students) + '\n'), historical=True)
        self.assertEqual(result, 0, report)
        self.assertEqual(report['student_reference_count'], 52)
        self.assertEqual(report['source_rows'], 52 * (79 + 42))
        self.assertEqual(len(report['assessments']), 104)
        for kind, count in (('mi', 79), ('riasec', 42)):
            with (output / (kind + '_assessment.csv')).open(encoding='utf-8-sig') as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), 52 * count)
        self.db.exists.assert_not_called()
