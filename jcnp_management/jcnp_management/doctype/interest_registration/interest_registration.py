# Copyright (c) 2026, SMB Digital Way and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class InterestRegistration(Document):
	def on_trash(self):
		# Consent belongs to this registration. Keep normal link/submission checks;
		# a protected consent must block deletion rather than become orphaned.
		for name in frappe.get_all(
			"Guardian Consent", filters={"interest_registration": self.name}, pluck="name"
		):
			frappe.delete_doc("Guardian Consent", name, ignore_permissions=True)
