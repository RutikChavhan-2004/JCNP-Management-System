"""Import-only report trigger contracts, without database or transport access."""

import csv
import io
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import frappe

from jcnp_management import career_report_service


class CareerReportImportTests(unittest.TestCase):
	def setUp(self):
		self.stack = ExitStack()
		self.addCleanup(self.stack.close)
		self.stack.enter_context(patch.object(frappe, "flags", frappe._dict(in_import=True)))
		self.generate = self.stack.enter_context(
			patch.object(career_report_service, "generate_and_attach_career_report")
		)
		self.doc = frappe._dict(
			doctype="MI Assessment", student="DUMMY-STUDENT", assessment_status="Completed",
			flags=frappe._dict(updater_reference=frappe._dict(doctype="Data Import", docname="DUMMY-IMPORT")),
		)

	def test_both_assessment_controllers_call_shared_trigger(self):
		from jcnp_management.jcnp_management.doctype.mi_assessment.mi_assessment import MIAssessment
		from jcnp_management.jcnp_management.doctype.riasec_assessment.riasec_assessment import RIASECAssessment

		for controller in (MIAssessment, RIASECAssessment):
			with self.subTest(controller=controller.__name__), patch.object(
				career_report_service, "generate_career_report_for_imported_assessment"
			) as trigger:
				controller.on_update(self.doc)
				trigger.assert_called_once_with(self.doc)

	def test_native_completed_import_uses_existing_service_and_keeps_flags(self):
		for kind in ("MI", "RIASEC"):
			with self.subTest(kind=kind):
				self.generate.reset_mock()
				self.doc.doctype = kind + " Assessment"
				result = career_report_service.generate_career_report_for_imported_assessment(self.doc)
				self.generate.assert_called_once_with("DUMMY-STUDENT")
				self.assertIs(result, self.generate.return_value)
				self.assertTrue(frappe.flags.in_import)

	def test_normal_save_and_submission_are_unchanged(self):
		frappe.flags.in_import = False
		career_report_service.generate_career_report_for_imported_assessment(self.doc)
		self.generate.assert_not_called()

	def test_migration_and_install_are_excluded(self):
		for flag in ("in_migrate", "in_install"):
			with self.subTest(flag=flag):
				frappe.flags[flag] = True
				career_report_service.generate_career_report_for_imported_assessment(self.doc)
				frappe.flags[flag] = False
		self.generate.assert_not_called()

	def test_non_native_import_and_incomplete_assessment_are_excluded(self):
		for changes in (
			{"flags": frappe._dict()}, {"assessment_status": "In Progress"},
			{"student": None}, {"doctype": "Other DocType"},
		):
			with self.subTest(changes=changes):
				doc = frappe._dict(self.doc)
				doc.update(changes)
				career_report_service.generate_career_report_for_imported_assessment(doc)
		self.generate.assert_not_called()

	def test_missing_other_assessment_returns_none(self):
		self.generate.return_value = None
		self.assertIsNone(career_report_service.generate_career_report_for_imported_assessment(self.doc))

	def test_pdf_failure_reaches_native_import_log(self):
		self.generate.side_effect = RuntimeError("Dummy PDF failure")
		with self.assertRaisesRegex(RuntimeError, "Dummy PDF failure"):
			career_report_service.generate_career_report_for_imported_assessment(self.doc)

	def test_pdf_attachment_preserves_binary_content(self):
		content = b"%PDF-1.4\n%\x93\x8c\x8b\x9e\n"
		with patch.object(frappe, "get_doc") as make_file:
			career_report_service.save_report_pdf("dummy.pdf", content, "Career Report", "DUMMY", is_private=1, df="report_pdf")
			self.assertIs(make_file.call_args.args[0]["content"], content)
			make_file.return_value.insert.assert_called_once_with(ignore_permissions=True)


class CareerReportNativeImportTests(unittest.TestCase):
	def test_both_import_orders_generate_one_readable_report_without_notifications(self):
		from jcnp_management.services.assessment_conversion import DOMAINS, convert, csv_columns, load_local_site_context
		from jcnp_management.tests.test_assessment_uniqueness import AssessmentUniquenessIntegrationTests

		fixture = AssessmentUniquenessIntegrationTests()
		self.addCleanup(fixture.doCleanups)
		fixture.setUp()
		masters, students, existing = load_local_site_context([{"student": s} for s in fixture.students])
		scores = {
			"MI": dict(zip(DOMAINS["MI"], [4, 3, 2, 1, 2, 3, 2, 1], strict=True)),
			"RIASEC": dict(zip(DOMAINS["RIASEC"], [2, 4, 3, 1, 2, 1], strict=True)),
		}
		pdfs = {}

		def save_pdf(filename, content, doctype, name, **kwargs):
			self.assertTrue(content.startswith(b"%PDF"))
			pdfs[name] = content
			return SimpleNamespace(file_url="/private/files/" + name + "-" + filename)

		tracked = ["User", "Email Queue", "Notification Log"]
		if frappe.db.table_exists("JCNP WhatsApp Delivery"):
			tracked.append("JCNP WhatsApp Delivery")
		before = {dt: frappe.db.count(dt) for dt in tracked}
		with patch.object(career_report_service, "save_report_pdf", side_effect=save_pdf):
			for student, order in zip(fixture.students, (("MI", "RIASEC"), ("RIASEC", "MI")), strict=True):
				with self.subTest(order=order):
					raw = [{
						"student": student, "assessment_type": kind, "question": q["text"],
						"score": scores[kind][q["domain"]], "completed_on": "2026-09-01 10:00:00",
					} for kind, bank in masters.items() for q in bank]
					outputs, validation = convert(raw, masters, students, existing)
					self.assertTrue(validation["valid"], validation["errors"])
					# Check the native import flag alone, without fixture suppression flags.
					frappe.flags.jcnp_suppress_email = False
					frappe.flags.jcnp_suppress_whatsapp = False
					self.import_csv(order[0], outputs[order[0]], csv_columns(order[0]))
					self.assertEqual(frappe.db.count("Career Report", {"student": student}), 0)
					self.import_csv(order[1], outputs[order[1]], csv_columns(order[1]))
					self.assertEqual(frappe.db.count("Career Report", {"student": student}), 1)
					name = frappe.db.get_value("Career Report", {"student": student}, "name")
					report = frappe.get_doc("Career Report", name)
					self.assertEqual(report.report_status, "Generated")
					self.assertEqual(report.mi_assessment, outputs["MI"][0]["name"])
					self.assertEqual(report.riasec_assessment, outputs["RIASEC"][0]["name"])
					self.assertEqual(report.holland_code, "IAR")
					self.assertEqual(report.top_mi_domain, "Linguistic")
					from pypdf import PdfReader

					reader = PdfReader(io.BytesIO(pdfs[name]), strict=True)
					text = "\n".join(page.extract_text() for page in reader.pages)
					for expected in ("Linguistic", "Investigative", "Artistic", "Realistic", "IAR", "High"):
						self.assertIn(expected, text)
					self.assertIsNotNone(report.report_pdf)
					# Retry the import trigger; the existing report/file must be reused.
					doc = frappe.get_doc("MI Assessment", outputs["MI"][0]["name"])
					doc.flags.updater_reference = {"doctype": "Data Import"}
					frappe.flags.in_import = True
					self.assertEqual(career_report_service.generate_career_report_for_imported_assessment(doc).name, name)
					frappe.flags.in_import = False
					self.assertEqual(frappe.db.count("Career Report", {"student": student}), 1)
		self.assertEqual(len(pdfs), 2)
		self.assertEqual(before, {dt: frappe.db.count(dt) for dt in before})
		fixture.sendmail.assert_not_called()
		fixture.email_queue.assert_not_called()

	def import_csv(self, kind, rows, columns):
		from frappe.core.doctype.data_import.importer import INSERT, Importer
		from frappe.core.doctype.file.file import File

		with tempfile.TemporaryDirectory(prefix="jcnp-report-import-") as tmp:
			path = Path(tmp) / "assessment.csv"
			with path.open("w", encoding="utf-8", newline="") as stream:
				writer = csv.DictWriter(stream, fieldnames=columns)
				writer.writeheader()
				writer.writerows(rows)
			data = frappe.get_doc({
				"doctype": "Data Import", "reference_doctype": kind + " Assessment", "import_type": INSERT,
				"mute_emails": 0, "submit_after_import": 0,
			}).insert(ignore_permissions=True)
			url = "/private/files/report-import-" + frappe.generate_hash(length=12) + ".csv"
			frappe.get_doc({
				"doctype": "File", "name": frappe.generate_hash(length=12), "file_name": path.name,
				"file_url": url, "is_private": 1, "attached_to_doctype": "Data Import", "attached_to_name": data.name,
			}).db_insert()
			data.import_file = url
			with patch.object(File, "get_content", return_value=path.read_text(encoding="utf-8")):
				data.save(ignore_permissions=True)
				importer = Importer(kind + " Assessment", data_import=data)
			logs = importer.import_data()
			self.assertEqual(len(logs), 1)
			self.assertTrue(logs[0].success, frappe.db.get_value("Data Import Log", {"data_import": data.name}, "exception"))
