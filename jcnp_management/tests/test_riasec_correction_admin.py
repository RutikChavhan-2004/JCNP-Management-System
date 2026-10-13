"""Dashboard API security and real upload/match/apply integration on local fixtures."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from openpyxl import load_workbook
from werkzeug.datastructures import FileStorage, MultiDict

from jcnp_management.services import riasec_correction_admin as admin
from jcnp_management.services.riasec_historical_correction import digest
from jcnp_management.tests import test_assessment_report_sync as fixtures


class CorrectionAdminSecurityTests(unittest.TestCase):
    def test_mutating_routes_are_post_only_and_not_guest(self):
        for function in (admin.upload_workbook,admin.match_workbook,admin.apply_correction):
            self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[function], ['POST'])
            self.assertNotIn(function,frappe.guest_methods)

    def test_guest_rejected_before_file_or_database_access(self):
        with patch.object(admin,'check_execution_site'), patch.object(frappe,'session',frappe._dict(user='Guest')), \
             patch.object(frappe,'get_doc') as get_doc:
            with self.assertRaises(frappe.PermissionError):
                admin.require_admin()
            get_doc.assert_not_called()

    def test_invalid_uploads_rejected(self):
        for name, content in (('file.csv',b'anything'),('file.xlsx',b'not a zip'),('file.xlsx',b'')):
            with self.subTest(name=name),self.assertRaises(ValueError):
                admin.validate_upload(name,content)


class CorrectionAdminLocalIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.AssessmentReportLocalIntegrationTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.student = self.fixture.students[0]
        self.paths = []
        self.tokens = []
        self.addCleanup(self.clean_artifacts)

    def clean_artifacts(self):
        for token in self.tokens:
            frappe.cache.delete_value(admin.PREFIX+token)
        for path in self.paths:
            path.unlink(missing_ok=True)

    def workbook_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'local.xlsx'
            self.fixture.direct_workbook(path,self.student)
            book=load_workbook(path)
            # Unique fixture bytes avoid deduplicating with any real private file.
            book.create_sheet('local-test-'+frappe.generate_hash(length=12)).cell(1,1,'LOCAL FIXTURE ONLY')
            book.save(path)
            return path.read_bytes()

    def upload(self):
        uploaded=FileStorage(stream=io.BytesIO(self.workbook_bytes()),
                             filename='riasec-admin-test-'+frappe.generate_hash(length=12)+'.xlsx')
        with patch.object(frappe,'request',SimpleNamespace(files=MultiDict([('file',uploaded)]))):
            result=admin.upload_workbook()
        file=frappe.get_doc('File',result['file_id'])
        self.paths.append(Path(file.get_full_path()))
        self.tokens.extend(r['token'] for r in result['records'] if r.get('token'))
        return result,file

    def test_upload_matches_without_writes_then_applies_and_attaches_private_audit(self):
        self.fixture.create_mi(self.student)
        ri=self.fixture.create_riasec(self.student)
        ri.assessment_items[0].score='1';ri.save(ignore_permissions=True);ri.reload()
        before=digest(ri.as_dict())
        report=self.fixture.report(self.student)
        self.assertEqual(report.holland_code,'ERI')
        result,file=self.upload()
        self.assertEqual(file.is_private,1)
        self.assertEqual(file.owner,frappe.session.user)
        ri.reload();self.assertEqual(digest(ri.as_dict()),before)
        selected=next(r for r in result['records'] if r['assessment']==ri.name)
        self.assertEqual(selected['status'],'ready')
        applied=admin.apply_correction(selected['token'])
        self.assertTrue(applied['success'])
        self.assertTrue(all(applied['checks'].values()))
        ri.reload();self.assertEqual(ri.holland_code,'REI')
        current=self.fixture.report(self.student)
        self.assertEqual(current.name,report.name)
        self.assertEqual(current.holland_code,'REI')
        audit_file=frappe.get_doc('File',{'file_url':applied['audit_url']})
        self.paths.append(Path(audit_file.get_full_path()))
        self.assertEqual(audit_file.is_private,1)
        self.assertEqual(audit_file.attached_to_name,ri.name)
        audit=json.loads(audit_file.get_content())
        self.assertEqual(audit['before']['holland_code'],'ERI')
        self.assertEqual(audit['after']['holland_code'],'REI')
        self.assertEqual(ri.docstatus,0)
        # Replay is blocked by changed before-image even before request commit
        # consumes its selection token.
        with self.assertRaises(frappe.ValidationError):
            admin.apply_correction(selected['token'])

    def test_stale_selection_and_changed_source_cannot_apply(self):
        ri=self.fixture.create_riasec(self.student)
        result,file=self.upload()
        selected=next(r for r in result['records'] if r['assessment']==ri.name)
        ri.assessment_items[0].question='Changed after matching';ri.save(ignore_permissions=True);ri.reload()
        before=digest(ri.as_dict())
        with self.assertRaises(frappe.ValidationError):
            admin.apply_correction(selected['token'])
        ri.reload();self.assertEqual(digest(ri.as_dict()),before)

    def test_changed_workbook_hash_cannot_apply(self):
        ri=self.fixture.create_riasec(self.student);ri.reload()
        result,file=self.upload()
        selected=next(r for r in result['records'] if r['assessment']==ri.name)
        before=digest(ri.as_dict())
        path=Path(file.get_full_path());original=path.read_bytes()
        book=load_workbook(path);book['riasec results'].cell(2,4,4);book.save(path)
        try:
            with self.assertRaises(frappe.ValidationError):
                admin.apply_correction(selected['token'])
            ri.reload();self.assertEqual(digest(ri.as_dict()),before)
        finally:
            path.write_bytes(original)

    def test_jcnp_admin_without_system_manager_can_upload_and_apply(self):
        self.fixture.create_mi(self.student)
        ri=self.fixture.create_riasec(self.student)
        email='correction-admin-'+frappe.generate_hash(length=12)+'@example.test'
        frappe.get_doc({'doctype':'User','email':email,'first_name':'Local Correction Admin',
                       'send_welcome_email':0,'enabled':1,'roles':[{'role':'JCNP Admin'}]}).insert(ignore_permissions=True)
        try:
            frappe.set_user(email)
            self.assertIn('JCNP Admin',frappe.get_roles())
            self.assertNotIn('System Manager',frappe.get_roles())
            result,file=self.upload()
            self.assertEqual(file.owner,email)
            selected=next(r for r in result['records'] if r['assessment']==ri.name)
            applied=admin.apply_correction(selected['token'])
            self.assertTrue(applied['success'])
            audit=frappe.get_doc('File',{'file_url':applied['audit_url']})
            self.paths.append(Path(audit.get_full_path()))
            self.assertEqual(audit.owner,email)
        finally:
            frappe.set_user('Administrator')
            frappe.clear_cache(user=email)

    def test_other_user_and_missing_tokens_rejected(self):
        ri=self.fixture.create_riasec(self.student)
        result,file=self.upload()
        selected=next(r for r in result['records'] if r['assessment']==ri.name)
        with patch.object(frappe,'session',frappe._dict(user='other@example.test')),patch.object(frappe,'only_for'):
            with self.assertRaises(frappe.ValidationError):
                admin.apply_correction(selected['token'])
            with self.assertRaises(frappe.PermissionError):
                admin.source_file(file.name)
        with self.assertRaises(frappe.ValidationError):
            admin.apply_correction('missing-token')

    def test_unmatched_record_has_no_token_and_oldest_attempt_is_independent(self):
        ri=self.fixture.create_riasec(self.student)
        ri.completed_on='2026-06-29 21:53:32';ri.save(ignore_permissions=True)
        result,file=self.upload()
        selected=next(r for r in result['records'] if r['assessment']==ri.name)
        self.assertEqual(selected['status'],'blocked')
        self.assertNotIn('token',selected)
        shared=[r for r in result['records'] if 'shared question template' in r.get('reason','')]
        self.assertEqual(shared, [])
        from jcnp_management.services.riasec_correction_safety import protect_effective_template
        self.assertIsNone(protect_effective_template(frappe, self.fixture.template.name))


if __name__ == '__main__':
    unittest.main()
