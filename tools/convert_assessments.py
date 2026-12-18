#!/usr/bin/env python3
"""Read-only converter for an explicitly selected local Frappe site."""
import argparse
import csv
import json
import os
from zipfile import BadZipFile
from pathlib import Path

from jcnp_management.services.assessment_conversion import (
    convert, load_local_site_context, read_raw, read_student_reference, write_outputs,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', required=True, help='Frappe site to read; no default site')
    parser.add_argument('--input', required=True)
    parser.add_argument('--output-dir', required=True, help='New directory; must not already exist')
    parser.add_argument('--sheet', help='XLSX worksheet name when multiple sheets are present')
    parser.add_argument(
        '--student-reference-file',
        help='UTF-8 CSV with an exact student column of destination Student IDs; destination duplicates are not checked',
    )
    parser.add_argument(
        '--allow-historical-mi-79',                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     
        action='store_true',
        help='Allow the approved historical 79-question MI dataset with only the known legacy question absent',
    )
    args = parser.parse_args()
    if not args.site.strip():
        parser.error('--site must not be empty')
    source = Path(args.input).resolve()
    output = Path(args.output_dir).resolve()
    if output.exists():
        parser.error('--output-dir must be a new directory')
    student_reference = None
    reference_metadata = {}
    if args.student_reference_file is not None:
        reference_path = Path(args.student_reference_file).resolve()
        reference_metadata = {
            'student_validation_source': str(reference_path),
            'student_reference_count': 0,
            'destination_existing_assessments_checked': False,
        }
        try:
            student_reference = read_student_reference(reference_path)
        except (ValueError, OSError, UnicodeError, csv.Error) as exc:
            report = {'schema_version': 1, 'valid': False, **reference_metadata,
                      'errors': [{'code': 'invalid_student_reference', 'message': str(exc)}]}
            write_outputs(output, {}, report)
            print(json.dumps(report))
            return 1
        reference_metadata['student_reference_count'] = len(student_reference)
    try:
        rows = read_raw(source, args.sheet)
    except (ValueError, OSError, BadZipFile) as exc:
        report = {'schema_version': 1, 'valid': False, **reference_metadata,
                  'errors': [{'code': 'invalid_input', 'message': str(exc)}]}
        write_outputs(output, {}, report)
        print(json.dumps(report))
        return 1
    import frappe
    bench = Path(__file__).resolve().parents[3]
    os.chdir(bench / 'sites')
    frappe.init(site=args.site, sites_path=str(bench / 'sites'))
    if frappe.conf.db_host not in (None, 'localhost', '127.0.0.1', '::1'):
        raise ValueError('Refusing a non-local database connection')
    frappe.connect()
    try:
        if student_reference is None:
            masters, students, existing = load_local_site_context(rows)
        else:
            masters, students, existing = load_local_site_context(rows, student_reference=student_reference)
        outputs, report = convert(
            rows,
            masters,
            students,
            existing,
            allow_historical_mi_79=args.allow_historical_mi_79,
        )
        report['site'] = args.site
        report['source_file'] = source.name
        report.update(reference_metadata)
        write_outputs(output, outputs, report)
    finally:
        frappe.db.rollback()
        frappe.destroy()
    print(json.dumps({'valid': report['valid'], 'errors': len(report['errors']), 'output_dir': str(output)}))
    return 0 if report['valid'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
    