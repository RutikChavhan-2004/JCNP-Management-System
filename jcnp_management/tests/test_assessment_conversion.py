"""Pure converter regressions; synthetic question masters, no site access."""
import csv
import tempfile
import unittest
from pathlib import Path

from jcnp_management.services.assessment_conversion import (
    DOMAINS, convert, csv_columns, read_raw, write_outputs,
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


if __name__ == '__main__':
    unittest.main()
