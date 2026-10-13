"""Frappe integration for the supplied JCNP ReportLab template."""

import hashlib
import json
import re
from contextlib import nullcontext

import frappe
from frappe.utils import cint, now_datetime

from jcnp_management.career_report_generator import REPORT_VERSION, build_career_assessment_pdf


MI_FIELDS = {
	"Linguistic": "linguistic_average",
	"Logical-Mathematical": "logical_mathematical_average",
	"Spatial": "spatial_average",
	"Bodily-Kinesthetic": "bodily_kinesthetic_average",
	"Musical": "musical_average",
	"Interpersonal": "interpersonal_average",
	"Intrapersonal": "intrapersonal_average",
	"Naturalistic": "naturalistic_average",
}

RIASEC_FIELDS = {
	"Realistic": "realistic_average",
	"Investigative": "investigative_average",
	"Artistic": "artistic_average",
	"Social": "social_average",
	"Enterprising": "enterprising_average",
	"Conventional": "conventional_average",
}

MI_DOMAIN_NAMES = {
	"Logical Mathematical": "Logical-Mathematical",
	"Bodily Kinesthetic": "Bodily-Kinesthetic",
}


def synchronize_completed_assessment_report(doc):
	"""Normal completed saves, including Drafts; native import has its own trigger."""
	if (
		any(frappe.flags.get(flag) for flag in ("in_import", "in_migrate", "in_install"))
		or doc.assessment_status != "Completed"
		or not doc.student
	):
		return None
	return generate_and_attach_career_report(doc.student)


def assessment_fingerprint(student, mi, riasec):
	"""Hash the PDF's inputs, including raw question wording, not save timestamps."""
	data = {"version": REPORT_VERSION, "student_name": student.full_name, "class": student.get("class")}
	for kind, doc, fields, text_field in (
		("mi", mi, MI_FIELDS, "mi_assessment_item"),
		("riasec", riasec, RIASEC_FIELDS, "question"),
	):
		data[kind] = {
			"assessment": doc.name,
			"scores": {field: float(doc.get(field) or 0) for field in fields.values()},
			"items": [(row.domain, row.get(text_field), float(row.score or 0)) for row in doc.assessment_items],
		}
	return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def generate_career_report_for_imported_assessment(doc):
	"""Generate within native Data Import, after the completed parent/items are saved.

	Keep ``in_import`` active so the existing report-ready notification guards apply.
	Errors propagate to the importer so a failed PDF cannot appear as a successful import.
	"""
	reference = doc.flags.get("updater_reference") or {}
	if (
		not frappe.flags.get("in_import")
		or frappe.flags.get("in_migrate")
		or frappe.flags.get("in_install")
		or reference.get("doctype") != "Data Import"
		or doc.doctype not in ("MI Assessment", "RIASEC Assessment")
		or doc.assessment_status != "Completed"
		or not doc.student
	):
		return None
	return generate_and_attach_career_report(doc.student)


def _completed_assessment(doctype, student):
	name = frappe.db.get_value(
		doctype,
		{"student": student, "assessment_status": "Completed"},
		"name",
		order_by="completed_on desc, creation desc",
	)
	return frappe.get_doc(doctype, name) if name else None


def _item_groups(rows, text_field, domain_aliases=None):
	groups = {}
	domain_aliases = domain_aliases or {}
	for row in rows:
		domain = domain_aliases.get(row.domain, row.domain)
		groups.setdefault(domain, []).append((row.get(text_field), float(row.score or 0)))
	return groups


def save_report_pdf(filename, content, doctype, name, *, is_private, df):
	"""Attach binary PDF bytes directly, avoiding a read/decode/re-encode cycle."""
	return frappe.get_doc({
		"doctype": "File",
		"file_name": filename,
		"content": content,
		"is_private": is_private,
		"attached_to_doctype": doctype,
		"attached_to_name": name,
		"attached_to_field": df,
	}).insert(ignore_permissions=True)


def generate_and_attach_career_report(student, force=False):
	"""Generate a report when both assessments are complete; otherwise return ``None``."""

	# Serialize this student's generation, including concurrent first reports.
	student_doc = frappe.get_doc("Student", student, for_update=True)
	mi = _completed_assessment("MI Assessment", student)
	riasec = _completed_assessment("RIASEC Assessment", student)
	if not mi or not riasec:
		return None

	existing_name = frappe.db.get_value(
		"Career Report",
		{"student": student},
		"name",
		order_by="creation desc",
		for_update=True,
	)
	report = frappe.get_doc("Career Report", existing_name, for_update=True) if existing_name else None
	fingerprint = assessment_fingerprint(student_doc, mi, riasec)
	if (report and report.report_status == "Generated" and report.report_pdf
		and report.get("assessment_fingerprint") == fingerprint and not cint(force)):
		return report

	# A regeneration must not resend the report-ready message.
	from jcnp_management.services.notification_suppression import suppress_notifications
	with suppress_notifications() if report else nullcontext():
		return _render_report(student_doc, mi, riasec, report, fingerprint)


def _render_report(student_doc, mi, riasec, report, fingerprint):
	student = student_doc.name
	if not report:
		report = frappe.get_doc({
			"doctype": "Career Report",
			"student": student,
			"report_status": "Generating",
			"report_version": REPORT_VERSION,
		})
		report.insert(ignore_permissions=True)
	else:
		report.report_status = "Generating"
		report.save(ignore_permissions=True)

	try:
		mi_scores = {label: float(mi.get(fieldname) or 0) for label, fieldname in MI_FIELDS.items()}
		riasec_scores = {label: float(riasec.get(fieldname) or 0) for label, fieldname in RIASEC_FIELDS.items()}
		mi_items = _item_groups(mi.assessment_items, "mi_assessment_item", MI_DOMAIN_NAMES)
		ri_items = _item_groups(riasec.assessment_items, "question")

		pdf_bytes, metadata = build_career_assessment_pdf(
			student_name=student_doc.full_name,
			student_class=student_doc.get("class"),
			mi_scores=mi_scores,
			riasec_scores=riasec_scores,
			mi_items=mi_items,
			ri_items=ri_items,
		)
		slug = re.sub(r"[^A-Za-z0-9]+", "_", student_doc.full_name or student).strip("_") or "Student"
		file_doc = save_report_pdf(
			f"{slug}_Career_Assessment_Report_{fingerprint[:12]}.pdf",
			pdf_bytes,
			"Career Report",
			report.name,
			is_private=1,
			df="report_pdf",
		)

		report.mi_assessment = mi.name
		report.riasec_assessment = riasec.name
		report.report_status = "Generated"
		report.generated_on = now_datetime()
		report.holland_code = metadata["holland_code"]
		report.top_mi_domain = metadata["top_mi_domains"][0]
		report.second_mi_domain = metadata["top_mi_domains"][1]
		report.third_mi_domain = metadata["top_mi_domains"][2]
		report.profile_summary = metadata["profile_summary"]
		report.report_pdf = file_doc.file_url
		report.report_version = metadata["report_version"]
		report.assessment_fingerprint = fingerprint
		report.save(ignore_permissions=True)
		return report
	except Exception:
		report.db_set("report_status", "Failed", update_modified=False)
		raise
