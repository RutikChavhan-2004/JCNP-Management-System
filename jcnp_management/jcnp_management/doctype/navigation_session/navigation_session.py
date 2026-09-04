# Copyright (c) 2026, SMB Digital Way and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import get_datetime, now_datetime


class NavigationSession(Document):
	def validate(self):
		self._validate_status_transition()
		if self.session_mode not in ("Online", "Offline", "Phone", "Video Call"):
			frappe.throw("Please select a valid session mode")
		if not get_datetime(self.session_date):
			frappe.throw("Session date and time are required")
		if self.status == "Proposed" and self.proposed_by not in ("Student", "Navigator"):
			frappe.throw("Proposed By is required for a session proposal")

	def _validate_status_transition(self):
		previous = self.get_doc_before_save()
		if not previous:
			self.status_changed_by = frappe.session.user
			self.status_changed_on = now_datetime()
			return
		if previous.status == self.status:
			return

		allowed = {
			"Proposed": {"Confirmed", "Cancelled"},
			"Confirmed": {"Scheduled", "In Progress", "Completed", "Cancelled"},
			"Scheduled": {"In Progress", "Completed", "Cancelled"},
			"In Progress": {"Completed", "Cancelled"},
			"Completed": set(),
			"Cancelled": set(),
		}
		if self.status not in allowed.get(previous.status, set()):
			frappe.throw(
				f"Session status cannot change from {previous.status} to {self.status}"
			)

		self.status_changed_by = frappe.session.user
		self.status_changed_on = now_datetime()
