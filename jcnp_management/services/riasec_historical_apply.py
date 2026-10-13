"""Direct correction of one selected historical assessment in an initialized site.

Run through bench execute on the intended server. No HTTP/SSH/cloud connection
is made by this module. This is not a whitelisted API or a bulk updater.
"""
import hashlib
import json
import os
from pathlib import Path

import frappe

from jcnp_management.services.riasec_historical_correction import (
    calculate_results, digest, read_workbook, select_attempt,
)
from jcnp_management.services.riasec_correction_safety import (
    protected_state, protect_effective_template, replace_items, unchanged_metadata,
)


def check_execution_site(site):
    if site not in ('s1.com', 'jcnpblr.frappe.cloud'):
        raise ValueError('Only the explicitly supported local or production site is permitted')


def apply_selected(excel, assessment, audit_path, *, commit=True):
    """Apply immediately after exact identity/source validation; no dry-run needed.

    The operator must deploy the tested sync code/schema and take a fresh backup
    before invocation. Inputs are explicit paths and one existing assessment ID.
    No local-dummy identity/timestamp override is supported on this path.
    """
    check_execution_site(getattr(frappe.local, 'site', None))
    frappe.only_for(['System Manager', 'JCNP Admin'])
    if not assessment or not isinstance(assessment, str):
        raise ValueError('One explicit assessment ID is required')
    source = Path(excel).resolve(strict=True)
    output = Path(audit_path).resolve()
    if output.exists() or not output.parent.is_dir():
        raise ValueError('Audit must be a new file in an existing private directory')
    if not frappe.db.has_column('Career Report', 'assessment_fingerprint'):
        raise ValueError('Deploy and synchronize the tested report schema before correction')
    attempts, duplicates = read_workbook(source)
    point = 'riasec_apply_' + frappe.generate_hash(length=10)
    frappe.db.savepoint(point)
    committed = False
    try:
        doc = frappe.get_doc('RIASEC Assessment', assessment, for_update=True)
        if doc.docstatus != 0 or doc.assessment_status != 'Completed':
            raise ValueError('Only existing Completed Draft assessments can be corrected; never submit/cancel')
        if not frappe.db.exists('Student', doc.student):
            raise ValueError('Assessment student link is invalid')
        protect_effective_template(frappe, doc.name)
        attempt = select_attempt(attempts, doc.student, doc.completed_on)
        # A second DB assessment for the same student/attempt must never be
        # resolved by assuming that whichever name was supplied is the right one.
        matching_names = frappe.get_all('RIASEC Assessment', filters={
            'student': doc.student, 'completed_on': doc.completed_on}, pluck='name')
        if matching_names != [doc.name]:
            raise ValueError('Ambiguous database student/timestamp identity; no update allowed')
        before = doc.as_dict()
        protected = protected_state(frappe, doc.name)
        results = calculate_results(attempt['items'])
        from jcnp_management.services.notification_suppression import suppress_notifications

        with suppress_notifications():
            replace_items(doc, attempt['items'], results)
            doc.save()  # Native validation/recalculation/report regeneration.
        doc.reload()
        after = doc.as_dict()
        actual = [{'question': r.question, 'domain': r.domain, 'score': r.score} for r in doc.assessment_items]
        reports = frappe.get_all('Career Report', filters={'student': doc.student},
                                fields=['name', 'riasec_assessment', 'report_status', 'report_pdf', 'holland_code', 'assessment_fingerprint'])
        mi_complete = frappe.db.exists('MI Assessment', {'student': doc.student, 'assessment_status': 'Completed'})
        expected_fingerprint = None
        if mi_complete:
            from jcnp_management.career_report_service import assessment_fingerprint
            expected_fingerprint = assessment_fingerprint(
                frappe.get_doc('Student', doc.student), frappe.get_doc('MI Assessment', mi_complete), doc)
        checks = {
            'exact_42_original_pairs': actual == attempt['items'],
            'seven_per_domain_and_results': calculate_results(actual) == results,
            'stored_results_match': all(doc.get(k) == v for k,v in results.items()),
            'metadata_preserved': unchanged_metadata(before, after),
            'draft_not_submitted': doc.docstatus == 0,
            'unrelated_data_and_question_bank_unchanged': protected_state(frappe, doc.name) == protected,
            'career_report_synchronized_if_both_complete': not mi_complete or any(
                r.riasec_assessment == doc.name and r.report_status == 'Generated'
                and r.report_pdf and r.holland_code == results['holland_code']
                and r.assessment_fingerprint == expected_fingerprint for r in reports),
        }
        if not all(checks.values()):
            raise ValueError(f'Correction validation failed; rolled back: {checks}')
        audit = {'site': frappe.local.site, 'assessment': doc.name, 'student': doc.student,
                 'mode': 'direct-apply', 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                 'excel_row': attempt['excel_row'], 'matching': 'Exact student ID + completion timestamp',
                 'duplicate_students_in_excel': duplicates, 'before': before, 'after': after,
                 'before_sha256': digest(before), 'checks': checks, 'career_reports': reports,
                 'transaction': 'validated; commit pending'}
        with os.fdopen(os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as stream:
            json.dump(audit, stream, indent=2, ensure_ascii=False, default=str)
            stream.write('\n')
        if commit:
            frappe.db.commit()
            committed = True
            audit['transaction'] = 'committed'
            output.write_text(json.dumps(audit, indent=2, ensure_ascii=False, default=str)+'\n')
        return {'assessment': doc.name, 'holland_code': doc.holland_code,
                'checks': checks, 'audit': str(output)}
    except Exception as exc:
        if committed:
            raise RuntimeError(f'Correction committed, but audit finalization failed: {output}') from exc
        frappe.db.rollback(save_point=point)
        raise
