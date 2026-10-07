#!/usr/bin/env python3
"""Local s1.com converter. Writes CSV/report files; never imports records."""
import argparse
import json
import os
from zipfile import BadZipFile
from pathlib import Path

from jcnp_management.services.assessment_conversion import (
    convert, load_local_site_context, read_raw, write_outputs,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', choices=['s1.com'], default='s1.com')
    parser.add_argument('--input', required=True)
    parser.add_argument('--output-dir', required=True, help='New directory; must not already exist')
    parser.add_argument('--sheet', help='XLSX worksheet name when multiple sheets are present')
    args = parser.parse_args()
    source = Path(args.input).resolve()
    output = Path(args.output_dir).resolve()
    if output.exists():
        parser.error('--output-dir must be a new directory')
    try:
        rows = read_raw(source, args.sheet)
    except (ValueError, OSError, BadZipFile) as exc:
        report = {'schema_version': 1, 'valid': False, 'errors': [{'code': 'invalid_input', 'message': str(exc)}]}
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
        masters, students, existing = load_local_site_context(rows)
        outputs, report = convert(rows, masters, students, existing)
        report['site'] = args.site
        report['source_file'] = source.name
        write_outputs(output, outputs, report)
    finally:
        frappe.db.rollback()
        frappe.destroy()
    print(json.dumps({'valid': report['valid'], 'errors': len(report['errors']), 'output_dir': str(output)}))
    return 0 if report['valid'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
