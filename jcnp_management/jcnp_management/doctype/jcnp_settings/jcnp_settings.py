# Copyright (c) 2026, SMB Digital Way and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class JCNPSettings(Document):
	def validate(self):
		from jcnp_management.services.whatsapp import validate_settings

		validate_settings(self)
