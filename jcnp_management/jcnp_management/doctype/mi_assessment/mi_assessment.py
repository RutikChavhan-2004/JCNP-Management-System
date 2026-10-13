# Copyright (c) 2026, SMB Digital Way and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class MIAssessment(Document):
	def before_insert(self):
		if (
			self.assessment_status not in ("Not Started", "In Progress")
			or any(frappe.flags.get(flag) for flag in ("in_import", "in_migrate", "in_install"))
		):
			return
		from jcnp_management.services.assessment_question_order import mixed_question_order

		self.assessment_items = mixed_question_order(self.assessment_items)
		for idx, row in enumerate(self.assessment_items, 1):
			row.idx = idx

	def on_update(self):
		from jcnp_management.career_report_service import (
			generate_career_report_for_imported_assessment, synchronize_completed_assessment_report,
		)

		generate_career_report_for_imported_assessment(self)
		synchronize_completed_assessment_report(self)
