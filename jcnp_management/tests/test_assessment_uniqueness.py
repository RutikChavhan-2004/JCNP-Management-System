"""Assessment uniqueness regressions; integration fixtures are always rolled back."""

import csv
import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import frappe


KINDS = ("MI", "RIASEC")


class AssessmentUniquenessSchemaTests(unittest.TestCase):
	def test_student_is_required_and_unique_only_on_assessment_parents(self):
		root = Path(__file__).resolve().parents[1] / "jcnp_management" / "doctype"
		for kind in KINDS:
			with self.subTest(kind=kind):
				name = kind.lower() + "_assessment"
				schema = json.loads((root / name / (name + ".json")).read_text())
				field = next(f for f in schema["fields"] if f["fieldname"] == "student")
				self.assertEqual(field["fieldtype"], "Link")
				self.assertEqual(field["options"], "Student")
				self.assertEqual(field["reqd"], 1)
				self.assertEqual(field["unique"], 1)


class AssessmentUniquenessIntegrationTests(unittest.TestCase):
	def setUp(self):
		if not getattr(frappe.local, "db", None):
			self.skipTest("Requires an initialized local Frappe test site with synced assessment schemas")
		self.rollback = frappe.db.rollback
		self.point = "assessment_unique_" + frappe.generate_hash(length=10)
		frappe.db.savepoint(self.point)
		self.addCleanup(self.rollback, save_point=self.point)
		self.stack = ExitStack()
		self.addCleanup(self.stack.close)
		self.stack.enter_context(patch.object(frappe.db, "commit"))
		self.stack.enter_context(patch.object(frappe, "publish_realtime"))
		self.sendmail = self.stack.enter_context(patch.object(frappe, "sendmail"))
		from frappe.email.doctype.email_queue.email_queue import EmailQueue

		self.email_queue = self.stack.enter_context(patch.object(EmailQueue, "new"))
		self.flags = dict(frappe.flags)
		self.addCleanup(self.restore_flags)
		frappe.flags.jcnp_suppress_email = True
		# Native in_import protects import hooks; unrelated fixture hooks are suppressed too.
		frappe.flags.jcnp_suppress_whatsapp = True
		for kind in KINDS:
			self.assertTrue(frappe.db.get_column_index("tab" + kind + " Assessment", "student", unique=True))
		marker = frappe.generate_hash(length=12)
		parent = frappe.get_doc({
			"doctype": "Parent Profile", "first_name": "Uniqueness Dummy", "last_name": marker,
			"mobile_no": "+919876543210", "email": f"parent-{marker}@example.test", "relationship": "Guardian",
		}).insert(ignore_permissions=True)
		self.students = []
		for i in range(2):
			student = frappe.get_doc({
				"doctype": "Student", "full_name": "Uniqueness Dummy", "last_name": f"{marker}-{i}",
				"class": "10", "city": "Local Test", "parent_profile": parent.name,
				"email": f"student-{marker}-{i}@example.test",
			}).insert(ignore_permissions=True)
			self.students.append(student.name)

	def restore_flags(self):
		frappe.flags.clear()
		frappe.flags.update(self.flags)

	def assessment(self, kind, student=None):
		return frappe.get_doc({
			"doctype": kind + " Assessment", "student": student or self.students[0],
			"naming_series": kind + "-Assessment-.#####", "assessment_status": "Not Started",
		})

	def duplicate(self, kind):
		first = self.assessment(kind).insert(ignore_permissions=True)
		second = self.assessment(kind)
		with self.assertRaises(frappe.UniqueValidationError):
			second.insert(ignore_permissions=True)
		self.assertNotEqual(first.name, second.name)
		self.assertEqual(frappe.db.count(kind + " Assessment", {"student": self.students[0]}), 1)

	def test_duplicate_mi(self):
		self.duplicate("MI")

	def test_duplicate_riasec(self):
		self.duplicate("RIASEC")

	def test_same_document_update(self):
		for kind in KINDS:
			with self.subTest(kind=kind):
				doc = self.assessment(kind).insert(ignore_permissions=True)
				doc.assessment_status = "In Progress"
				doc.save(ignore_permissions=True)
				self.assertEqual(frappe.get_doc(doc.doctype, doc.name).assessment_status, "In Progress")
				self.assertEqual(frappe.db.count(doc.doctype, {"student": self.students[0]}), 1)

	def test_different_students_and_both_types(self):
		for kind in KINDS:
			for student in self.students:
				doc = self.assessment(kind, student).insert(ignore_permissions=True)
				self.assertEqual(frappe.get_doc(doc.doctype, doc.name).student, student)
				self.assertEqual(frappe.db.count(doc.doctype, {"student": student}), 1)

	def test_api_insert(self):
		from frappe.client import insert

		for kind in KINDS:
			with self.subTest(kind=kind):
				insert(self.assessment(kind).as_dict())
				with self.assertRaises(frappe.UniqueValidationError):
					insert(self.assessment(kind).as_dict())

	def test_low_level_db_insert(self):
		for kind in KINDS:
			with self.subTest(kind=kind):
				self.assessment(kind).insert(ignore_permissions=True)
				doc = self.assessment(kind)
				doc.name = "BYPASS-" + frappe.generate_hash(length=12)
				with self.assertRaises(frappe.UniqueValidationError):
					doc.db_insert()

	def test_ignore_validate_cannot_bypass_constraint(self):
		for kind in KINDS:
			with self.subTest(kind=kind):
				self.assessment(kind).insert(ignore_permissions=True)
				doc = self.assessment(kind)
				doc.flags.ignore_validate = True
				with self.assertRaises(frappe.UniqueValidationError):
					doc.insert(ignore_permissions=True)

	def test_reassign_to_occupied_student_is_blocked(self):
		for kind in KINDS:
			with self.subTest(kind=kind):
				first = self.assessment(kind).insert(ignore_permissions=True)
				second = self.assessment(kind, self.students[1]).insert(ignore_permissions=True)
				second.student = self.students[0]
				with self.assertRaises(frappe.UniqueValidationError):
					second.save(ignore_permissions=True)
				self.assertEqual(frappe.get_doc(second.doctype, second.name).student, self.students[1])
				self.assertEqual(frappe.get_doc(first.doctype, first.name).student, self.students[0])

	def test_native_data_import_duplicate_then_different_student(self):
		from frappe.core.doctype.data_import.importer import INSERT, Importer
		from frappe.core.doctype.file.file import File

		for kind in KINDS:
			with self.subTest(kind=kind), tempfile.TemporaryDirectory(prefix="jcnp-unique-") as tmp:
				first = self.assessment(kind).insert(ignore_permissions=True)
				duplicate_name = "DUPLICATE-" + frappe.generate_hash(length=12)
				valid_name = "VALID-" + frappe.generate_hash(length=12)
				path = Path(tmp) / "assessments.csv"
				with path.open("w", newline="", encoding="utf-8") as stream:
					writer = csv.writer(stream)
					writer.writerow(["name", "student", "naming_series", "assessment_status"])
					for name, student in zip((duplicate_name, valid_name), self.students, strict=True):
						writer.writerow([name, student, kind + "-Assessment-.#####", "Not Started"])
				data = frappe.get_doc({
					"doctype": "Data Import", "reference_doctype": kind + " Assessment",
					"import_type": INSERT, "mute_emails": 0, "submit_after_import": 0,
				}).insert(ignore_permissions=True)
				url = "/private/files/unique-" + frappe.generate_hash(length=12) + ".csv"
				frappe.get_doc({
					"doctype": "File", "name": frappe.generate_hash(length=12), "file_name": path.name,
					"file_url": url, "is_private": 1,
					"attached_to_doctype": "Data Import", "attached_to_name": data.name,
				}).db_insert()
				data.import_file = url
				with patch.object(File, "get_content", return_value=path.read_text(encoding="utf-8")):
					data.save(ignore_permissions=True)
					importer = Importer(kind + " Assessment", data_import=data)
				self.assertFalse([w for w in importer.import_file.get_warnings() if w.get("type") != "info"])
				process = importer.process_doc
				payload_point = "unique_payload_" + frappe.generate_hash(length=10)

				def process_payload(doc):
					frappe.db.savepoint(payload_point)
					return process(doc)

				with patch.object(importer, "process_doc", side_effect=process_payload), patch.object(
					frappe.db, "rollback", side_effect=lambda *a, **kw: self.rollback(save_point=payload_point)
				):
					logs = importer.import_data()
				self.assertEqual(len(logs), 2)
				self.assertFalse(logs[0].success)
				error = frappe.db.get_value("Data Import Log", {"data_import": data.name, "success": 0}, "exception")
				self.assertIn("UniqueValidationError", error)
				self.assertTrue(logs[1].success)
				self.assertFalse(frappe.db.exists(first.doctype, duplicate_name))
				self.assertEqual(frappe.db.count(first.doctype, {"student": self.students[0]}), 1)
				self.assertEqual(frappe.get_doc(first.doctype, valid_name).student, self.students[1])
		self.sendmail.assert_not_called()
		self.email_queue.assert_not_called()
