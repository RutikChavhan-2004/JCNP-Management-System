# Copyright (c) 2026, SMB Digital Way and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class NavigatorAssignment(Document):
	def on_update(self):
		from jcnp_management.services.assignment_notifications import notify_assignment

		previous = self.get_doc_before_save()
		if self.assignment_status not in ("Assigned", "Active"):
			return
		if previous and previous.assignment_status in ("Assigned", "Active") and (
			previous.student == self.student
			and previous.navigator_profile == self.navigator_profile
		):
			return
		notify_assignment(self)
