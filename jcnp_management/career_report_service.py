"""Frappe integration for the supplied JCNP ReportLab template."""

import re

import frappe
from frappe.utils import cint, now_datetime
from frappe.utils.file_manager import save_file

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


def generate_and_attach_career_report(student, force=False):
	"""Generate a report when both assessments are complete; otherwise return ``None``."""

	mi = _completed_assessment("MI Assessment", student)
	riasec = _completed_assessment("RIASEC Assessment", student)
	if not mi or not riasec:
		return None

	existing_name = frappe.db.get_value(
		"Career Report",
		{"student": student},
		"name",
		order_by="creation desc",
	)
	report = frappe.get_doc("Career Report", existing_name) if existing_name else None
	if report and report.report_status == "Generated" and report.report_pdf and not cint(force):
		return report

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
		student_doc = frappe.get_doc("Student", student)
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
		file_doc = save_file(
			f"{slug}_Career_Assessment_Report.pdf",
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
		report.save(ignore_permissions=True)
		return report
	except Exception:
		report.db_set("report_status", "Failed", update_modified=False)
		raise
