#!/usr/bin/env python3
"""Correct one explicitly selected LOCAL dummy RIASEC assessment; dry-run by default.

Production sites are deliberately unsupported. Never submits an assessment.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path

from jcnp_management.services.riasec_historical_correction import (
    RESULT_FIELDS, calculate_results, digest, read_workbook, select_attempt,
)

from jcnp_management.services.riasec_correction_safety import (
    protected_state, unchanged_metadata, replace_items, protect_effective_template,
)

BENCH = Path(__file__).resolve().parents[3]
SITE = 's1.com'
BACKUP_PREFIX = '20261012_180631-s1_com'


def check_site(site):
    if site != SITE:
        raise ValueError('Only the local s1.com site is permitted. Cloud access is unsupported.')


def write_report(path, report):
    # New private artifact; never overwrite a reviewed dry-run or audit report.
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False, default=str)
        stream.write('\n')


def backups():
    directory = BENCH / 'sites' / SITE / 'private' / 'backups'
    paths = [directory / (BACKUP_PREFIX + suffix) for suffix in (
        '-database.sql.gz', '-site_config_backup.json', '-files.tar', '-private-files.tar')]
    if any(not p.is_file() or not p.stat().st_size for p in paths):
        raise ValueError('Required local 18:06 backup set is missing or empty')
    with gzip.open(paths[0], 'rb') as stream:
        while stream.read(1024 * 1024):
            pass  # Validate gzip integrity without restoring or exposing database contents.
    return [{'file': str(p), 'bytes': p.stat().st_size} for p in paths]


def run(args):
    check_site(args.site)  # Before initializing Frappe or opening a DB socket.
    source = Path(args.excel).resolve(strict=True)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    attempts, duplicates = read_workbook(source)
    output = Path(args.report).resolve()
    if output.exists() or not output.parent.is_dir():
        raise ValueError('--report must name a new file in an existing directory')
    backup = backups()
    import frappe

    os.chdir(BENCH / 'sites')
    frappe.init(site=SITE, sites_path=str(BENCH / 'sites'))
    if frappe.conf.db_host not in (None, 'localhost', '127.0.0.1', '::1'):
        frappe.destroy()
        raise ValueError('Refusing a remote database host')
    frappe.connect()
    try:
        frappe.set_user('Administrator')
        doc = frappe.get_doc('RIASEC Assessment', args.assessment, for_update=args.apply)
        if doc.docstatus != 0:
            raise ValueError('Only existing Draft local test assessments are supported; never submit/cancel')
        if doc.assessment_status != 'Completed':
            raise ValueError('Select an already Completed local dummy assessment to avoid completion events')
        if not frappe.db.exists('Student', doc.student):
            raise ValueError('Assessment has no valid local student link')
        protect_effective_template(frappe, doc.name)
        before = doc.as_dict()
        attempt = select_attempt(attempts, doc.student, doc.completed_on,
                                 args.excel_row, args.local_dummy_test)
        results = calculate_results(attempt['items'])
        protected = protected_state(frappe, doc.name)
        plan = {'site': SITE, 'assessment': doc.name, 'source_sha256': source_hash,
                'excel_row': attempt['excel_row'], 'excel_completed_on': attempt['completed_on'],
                'local_dummy_test': args.local_dummy_test, 'before_sha256': digest(before),
                'items': attempt['items'], 'results': results, 'protected_state': protected}
        token = digest(plan)
        proposed = dict(before)
        proposed['assessment_items'] = attempt['items']
        proposed.update(results)
        report = {'mode': 'apply' if args.apply else 'dry-run', 'source_file': str(source),
                  'plan': plan, 'plan_sha256': token, 'backup': backup,
                  'duplicate_students_in_excel': duplicates, 'before': before, 'proposed': proposed,
                  'row_strategy': 'Replace complete child table with verified Excel question/domain/score triples; no old idx mapping',
                  'matching': 'EXPLICIT LOCAL DUMMY TEST; timestamp difference retained' if args.local_dummy_test else 'Exact student + completed_on',
                  'career_reports': 'Selected student Career Report and PDF synchronize through normal controller hooks; unrelated reports/files remain protected.'}
        if args.apply:
            if not args.approved_report:
                raise ValueError('--apply requires the reviewed --approved-report dry-run JSON')
            approved = json.loads(Path(args.approved_report).read_text())
            if (approved.get('mode') != 'dry-run' or approved.get('plan_sha256') != token
                    or digest(approved.get('plan')) != token):
                raise ValueError('Reviewed plan is stale or differs from this correction; rerun dry-run')
            from jcnp_management.services.notification_suppression import suppress_notifications

            with suppress_notifications():
                replace_items(doc, attempt['items'], results)
                doc.save()  # Normal Frappe validation; retains Draft and completion metadata.
            doc.reload()
            after = doc.as_dict()
            actual = [{'question': r.question, 'domain': r.domain, 'score': r.score} for r in doc.assessment_items]
            checks = {
                'exact_42_question_domain_score_pairs': actual == attempt['items'],
                'seven_per_domain': len(actual) == 42 and calculate_results(actual) == results,
                'derived_results': all(doc.get(k) == v for k, v in results.items()),
                'unrelated_parent_metadata_preserved': unchanged_metadata(before, after),
                'draft_not_submitted': doc.docstatus == 0,
                'protected_tables_and_fixtures_unchanged': protected_state(frappe, doc.name) == protected,
            }
            report.update(after=after, validation=checks)
            report['synchronized_career_reports'] = frappe.get_all('Career Report',
                filters={'student': doc.student}, fields=['name', 'report_pdf', 'holland_code', 'assessment_fingerprint'])
            if not all(checks.values()):
                raise ValueError(f'Validation failed; transaction rolled back: {checks}')
            # Write audit before commit so artifact failure cannot silently lose the before-image.
            report['transaction'] = 'validated; commit pending'
            write_report(output, report)
            frappe.db.commit()
            report['transaction'] = 'committed'
            # Existing private artifact is ours; record successful completion.
            output.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + '\n')
        else:
            report['validation'] = {'workbook_mapping_valid': True, 'exact_42_items_seven_per_domain': True,
                                    'database_writes': False}
            write_report(output, report)
        print(json.dumps({'mode': report['mode'], 'report': str(output), 'holland_code': results['holland_code'],
                          'validation': report['validation']}))
    finally:
        try:
            frappe.db.rollback()
        finally:
            frappe.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', required=True)
    parser.add_argument('--excel', required=True)
    parser.add_argument('--assessment', required=True, help='One existing assessment ID; no bulk mode')
    parser.add_argument('--excel-row', type=int, help='One-based original worksheet row')
    parser.add_argument('--local-dummy-test', action='store_true',
                        help='Explicitly test an Excel attempt on the same local dummy student, preserving its different timestamp')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--dry-run', action='store_true', help='Default: produce a plan without saving')
    mode.add_argument('--apply', action='store_true')
    parser.add_argument('--approved-report', help='Reviewed dry-run report, required for --apply')
    parser.add_argument('--report', required=True, help='New private before/after JSON artifact')
    args = parser.parse_args()
    try:
        run(args)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f'Correction stopped: {exc}\n')


if __name__ == '__main__':
    main()
