# Copyright (c) 2026, SMB Digital Way and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class RIASECAssessment(Document):
	def on_update(self):
		from jcnp_management.career_report_service import generate_career_report_for_imported_assessment

		generate_career_report_for_imported_assessment(self)
