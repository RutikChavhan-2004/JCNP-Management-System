# Copyright (c) 2026, SMB Digital Way and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class RIASECAssessment(Document):
	def validate(self):
		# Completed historical Drafts recalculate without changing completion data.
		# Aggregate-only imports without answers retain their supplied results.
		if self.assessment_status == "Completed" and self.assessment_items:
			from jcnp_management.services.assessment_results import riasec_results

			try:
				self.update(riasec_results(self.assessment_items))
			except ValueError as exc:
				frappe.throw(str(exc))

	def on_update(self):
		from jcnp_management.career_report_service import (
			generate_career_report_for_imported_assessment, synchronize_completed_assessment_report,
		)

		generate_career_report_for_imported_assessment(self)
		synchronize_completed_assessment_report(self)
