#!/usr/bin/env python3
"""Refresh only Student-0006's LOCAL report and audit unchanged assessment data."""
import argparse
import hashlib
import json
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, help='New private local JSON verification artifact')
    args = parser.parse_args()
    output = Path(args.report).resolve()
    if output.exists() or not output.parent.is_dir():
        parser.error('--report must be a new file in an existing directory')
    import frappe
    from pypdf import PdfReader
    from jcnp_management.career_report_service import generate_and_attach_career_report
    from jcnp_management.services.riasec_historical_correction import digest, read_workbook
    from jcnp_management.services.assessment_results import RIASEC_DOMAINS, riasec_results
    from jcnp_management.services.notification_suppression import suppress_notifications

    bench = Path(__file__).resolve().parents[3]
    os.chdir(bench / 'sites')
    frappe.init(site='s1.com', sites_path=str(bench / 'sites'))
    if frappe.conf.db_host not in (None, 'localhost', '127.0.0.1', '::1'):
        raise RuntimeError('Local database only')
    frappe.connect()
    frappe.set_user('Administrator')
    student = 'Student-0006'
    assessment = 'RIASEC-RAW-3dfd0332e53b52002f949b50'

    def protected():
        state = {}
        for table in ('RIASEC Assessment', 'RIASEC Assessment Item', 'MI Assessment', 'MI Assessment Item',
                      'Student', 'Parent Profile', 'Career Report', 'Notification Log', 'Email Queue', 'JCNP WhatsApp Delivery'):
            if not frappe.db.table_exists(table):
                continue
            if table == 'Career Report':
                rows = frappe.db.sql('SELECT * FROM `tabCareer Report` WHERE student!=%s ORDER BY name', (student,), as_dict=True)
            else:
                rows = frappe.db.sql(f'SELECT * FROM `tab{table}` ORDER BY name', as_dict=True)
            state[table] = digest(rows)
        for path in (bench / 'apps/jcnp_management/jcnp_management/fixtures').glob('*assessment_item.json'):
            state[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        return state

    try:
        ri = frappe.get_doc('RIASEC Assessment', assessment)
        if ri.student != student or ri.docstatus != 0 or ri.assessment_status != 'Completed':
            raise RuntimeError('Expected selected Completed local Draft assessment')
        original = bench.parent / 'Downloads' / 'data migration test results.xlsx'
        attempts, _ = read_workbook(original)
        attempt = next(a for a in attempts if a['student'] == student and a['excel_row'] == 5)
        actual_items = [{'question': r.question, 'domain': r.domain, 'score': r.score} for r in ri.assessment_items]
        if actual_items != attempt['items']:
            raise RuntimeError('Selected local assessment does not match the verified original Excel')
        results = riasec_results(ri.assessment_items)
        assert all(ri.get(k) == v for k,v in results.items())
        before_sources = protected()
        name = frappe.db.get_value('Career Report', {'student': student}, 'name')
        before_report = frappe.get_doc('Career Report', name).as_dict() if name else None
        with suppress_notifications():
            report = generate_and_attach_career_report(student)
            if report is None:
                raise RuntimeError('Both completed local assessments are required')
            file = frappe.get_doc('File', {'file_url': report.report_pdf})
            pdf_path = Path(file.get_full_path())
            text = '\n'.join(page.extract_text() for page in PdfReader(str(pdf_path)).pages)
            normalized = ' '.join(text.split())
            checks = {
                'assessment_matches_original_42_pairs': actual_items == attempt['items'],
                'expected_domain_averages': [ri.get(d.lower()+'_average') for d in RIASEC_DOMAINS] == [3.29,2.86,2.57,2.71,3.14,2.0],
                'report_holland_code_REI': report.holland_code == 'REI' and 'REI' in text,
                'report_references_selected_assessment': report.riasec_assessment == assessment,
                'same_existing_report_id': not before_report or report.name == before_report['name'],
                'exactly_one_report_for_student': frappe.db.count('Career Report', {'student':student}) == 1,
                'pdf_contains_all_original_questions': all(' '.join(i['question'].split()) in normalized for i in actual_items),
                'all_source_data_other_reports_and_notifications_unchanged': protected() == before_sources,
                'unchanged_regeneration_reuses_pdf': generate_and_attach_career_report(student).report_pdf == report.report_pdf,
            }
        if not all(checks.values()):
            raise RuntimeError(f'Local verification failed; rollback: {checks}')
        audit = {'site':'s1.com', 'student':student, 'assessment':assessment, 'checks':checks,
                 'before_report':before_report, 'after_report':report.as_dict(), 'assessment_results':results,
                 'protected_fingerprints':before_sources, 'pdf_path':str(pdf_path),
                 'pdf_sha256':hashlib.sha256(pdf_path.read_bytes()).hexdigest(),
                 'transaction':'validated; commit pending'}
        with os.fdopen(os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w') as stream:
            json.dump(audit, stream, indent=2, default=str)
            stream.write('\n')
        frappe.db.commit()
        audit['transaction'] = 'committed'
        output.write_text(json.dumps(audit, indent=2, default=str)+'\n')
        print(json.dumps({'report':report.name,'holland_code':report.holland_code,'checks':checks,'audit':str(output)}))
    finally:
        frappe.db.rollback()
        frappe.destroy()


if __name__ == '__main__':
    main()
