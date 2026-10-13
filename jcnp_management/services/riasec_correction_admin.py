"""Admin dashboard correction endpoints. All files stay private and site-local."""
import hashlib
import io
import json
import secrets
import tempfile
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import frappe

from jcnp_management.services.riasec_historical_apply import apply_selected, check_execution_site
from jcnp_management.services.riasec_historical_correction import calculate_results, digest, read_workbook, select_attempt
from jcnp_management.services.riasec_correction_safety import protect_effective_template

MAX_UPLOAD = 10 * 1024 * 1024
PREFIX = 'jcnp_riasec_correction:'


def require_admin():
    check_execution_site(getattr(frappe.local, 'site', None))
    if frappe.session.user == 'Guest':
        raise frappe.PermissionError('Login as a JCNP Admin or System Manager')
    frappe.only_for(['JCNP Admin', 'System Manager'])


def validate_upload(filename, content):
    if not filename or Path(filename).suffix.lower() != '.xlsx':
        raise ValueError('Upload the original .xlsx workbook')
    if not content or len(content) > MAX_UPLOAD:
        raise ValueError('Workbook must be nonempty and no larger than 10 MB')
    try:
        with ZipFile(io.BytesIO(content)) as archive:
            if sum(i.file_size for i in archive.infolist()) > 50 * 1024 * 1024:
                raise ValueError('Expanded workbook is too large')
    except BadZipFile as exc:
        raise ValueError('Invalid XLSX workbook') from exc
    with tempfile.TemporaryDirectory(prefix='riasec-upload-') as directory:
        path = Path(directory)/'source.xlsx'
        path.write_bytes(content)
        read_workbook(path)  # Verify the original schema and all numeric answers before storing.


def source_file(file_id):
    file = frappe.get_doc('File', file_id)
    if file.owner != frappe.session.user or not file.is_private or not str(file.file_url or '').startswith('/private/files/'):
        raise frappe.PermissionError('Use your own private workbook uploaded from this correction page')
    root = Path(frappe.get_site_path('private', 'files')).resolve()
    path = Path(file.get_full_path()).resolve(strict=True)
    if not path.is_relative_to(root) or path.suffix.lower() != '.xlsx':
        raise frappe.PermissionError('Invalid private workbook path')
    content = path.read_bytes()
    validate_upload(file.file_name, content)
    return file, path, hashlib.sha256(content).hexdigest()


@frappe.whitelist(methods=['POST'])
def upload_workbook():
    require_admin()
    uploaded = frappe.request.files.get('file')
    if uploaded is None:
        frappe.throw('Choose the original Excel workbook')
    content = uploaded.stream.read(MAX_UPLOAD + 1)
    try:
        validate_upload(uploaded.filename, content)
    except (ValueError, KeyError, BadZipFile) as exc:
        frappe.throw(str(exc))
    file = frappe.get_doc({'doctype':'File', 'file_name':Path(uploaded.filename).name,
                           'is_private':1, 'content':content}).insert(ignore_permissions=True)
    return match_workbook(file.name)


@frappe.whitelist(methods=['POST'])
def match_workbook(file_id):
    require_admin()
    file, source, source_hash = source_file(file_id)
    attempts, duplicates = read_workbook(source)
    records = []
    # Completed parents are only read here; upload/matching does not update answers.
    for name in frappe.get_all('RIASEC Assessment', pluck='name', order_by='name asc'):
        doc = frappe.get_doc('RIASEC Assessment', name)
        row = {'assessment':doc.name, 'student':doc.student, 'completed_on':doc.completed_on,
               'student_name':frappe.db.get_value('Student',doc.student,'full_name') or doc.student,
               'current_code':doc.holland_code, 'status':'blocked'}
        try:
            doc.check_permission('write')
            if doc.docstatus != 0 or doc.assessment_status != 'Completed':
                raise ValueError('Only Completed Draft assessments are eligible')
            protect_effective_template(frappe,doc.name)
            attempt = select_attempt(attempts,doc.student,doc.completed_on)
            ids = frappe.get_all('RIASEC Assessment',filters={'student':doc.student,'completed_on':doc.completed_on},pluck='name')
            if ids != [doc.name]:
                raise ValueError('Duplicate database student/timestamp identity')
            results = calculate_results(attempt['items'])
            current = [{'question':r.question,'domain':r.domain,'score':r.score} for r in doc.assessment_items]
            correct = current == attempt['items'] and all(doc.get(k)==v for k,v in results.items())
            token = secrets.token_urlsafe(32)
            frappe.cache.set_value(PREFIX+token, {'site':frappe.local.site,'user':frappe.session.user,
                'file_id':file.name,'source_sha256':source_hash,'assessment':doc.name,'before_sha256':digest(doc.as_dict())},
                expires_in_sec=3600)
            row.update(status='already_correct' if correct else 'ready', token=token,
                       excel_row=attempt['excel_row'], expected_code=results['holland_code'],
                       items=attempt['items'], results=results,
                       reason='Questions/results already match; apply can refresh an older report' if correct else 'Exact student and completion timestamp match')
        except (ValueError, TypeError, frappe.PermissionError) as exc:
            row['reason'] = str(exc)
        records.append(row)
    return {'file_id':file.name,'file_name':file.file_name,'records':records,
            'duplicate_students_in_excel':duplicates, 'source_sha256':source_hash,
            'eligible':sum(r['status'] in ('ready','already_correct') for r in records)}


@frappe.whitelist(methods=['POST'])
def apply_correction(token):
    require_admin()
    plan = frappe.cache.get_value(PREFIX+str(token))
    if not plan or plan['user'] != frappe.session.user or plan['site'] != frappe.local.site:
        frappe.throw('Selection expired or belongs to another user. Upload/match the workbook again.')
    file, source, source_hash = source_file(plan['file_id'])
    if source_hash != plan['source_sha256']:
        frappe.throw('Uploaded workbook changed. Match it again before applying.')
    doc = frappe.get_doc('RIASEC Assessment',plan['assessment'],for_update=True)
    doc.check_permission('write')
    if digest(doc.as_dict()) != plan['before_sha256']:
        frappe.throw('Assessment changed after matching. Match it again before applying.')
    audit_path = Path(frappe.get_site_path('private','files',f'riasec-correction-{secrets.token_hex(16)}.json')).resolve()
    try:
        result = apply_selected(str(source),doc.name,str(audit_path),commit=False)
        audit = json.loads(audit_path.read_text())
        audit['transaction'] = 'committed'
        # Store the audit as a private attachment in the same DB transaction.
        # Native File rollback cleanup removes it if this transaction fails.
        audit_path.unlink()
        audit_file = frappe.get_doc({'doctype':'File','file_name':audit_path.name,'is_private':1,
            'content':json.dumps(audit,indent=2,ensure_ascii=False,default=str).encode(),
            'attached_to_doctype':'RIASEC Assessment','attached_to_name':doc.name}).insert(ignore_permissions=True)
        # Request-level POST commit atomically includes the correction and audit.
        # Consume tokens only after a successful commit so failures remain retryable.
        frappe.db.after_commit.add(lambda:frappe.cache.delete_value(PREFIX+str(token)))
        return {'success':True,'assessment':result['assessment'],'holland_code':result['holland_code'],
                'checks':result['checks'],'audit_url':audit_file.file_url,
                'career_reports':audit['career_reports']}
    except Exception:
        audit_path.unlink(missing_ok=True)
        # Frappe's request handler rolls the transaction and file callbacks back.
        raise
