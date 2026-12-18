# Copyright (c) 2026, SMB Digital Way and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import now_datetime
from frappe.model.document import Document


class NavigatorProfile(Document):
	def validate(self):
		self.email = (self.email or "").strip().lower()
		if not self.email:
			frappe.throw("Email is required for a Navigator application.")
		if not self.safeguarding_declaration:
			frappe.throw("The safeguarding declaration must be accepted.")
		if self.is_new():
			# Navigator signup is a direct portal-registration flow. The User and
			# temporary password are created in the same successful submission.
			self.status = "Active"
			self.active = 1
		duplicate = frappe.db.get_value(
			"Navigator Profile",
			{"email": self.email, "name": ["!=", self.name or ""]},
			"name",
		)
		if duplicate:
			frappe.throw("A Navigator application already exists for this email address.")

	def after_insert(self):
		if (
			frappe.flags.get("jcnp_suppress_email")
			or frappe.flags.get("in_import")
			or frappe.flags.get("in_migrate")
		):
			return

		self._create_applicant_user()

	def on_update(self):
		if (
			frappe.flags.get("jcnp_suppress_email")
			or frappe.flags.get("in_import")
			or frappe.flags.get("in_migrate")
		):
			return

		if self.status == "Active":
			self._activate_navigator_user()
		elif self.status == "Inactive":
			self.db_set("active", 0, update_modified=False)
			self._disable_navigator_user()

	def _create_applicant_user(self):
		existing_user = frappe.db.get_value("User", {"email": self.email}, "name")
		if existing_user:
			frappe.throw(
				"This email already has a JCNP account. Please use a different email for the Navigator application."
			)

		user = frappe.get_doc({
			"doctype": "User",
			"email": self.email,
			"first_name": self.navigator_name or "Navigator",
			"last_name": self.navigator_last_name or "",
			"enabled": 1,
			"user_type": "Website User",
			"send_welcome_email": 0,
		})
		user.append("roles", {"role": "JCNP Navigator Applicant"})
		user.insert(ignore_permissions=True)
		self.db_set("user", user.name, update_modified=False)
		self.user = user.name

	def _activate_navigator_user(self):
		if not self.user or not frappe.db.exists("User", self.user):
			frappe.throw("Navigator applicant User is missing. Create or link the User before activation.")

		user = frappe.get_doc("User", self.user)
		already_active = any(row.role == "JCNP Navigator" for row in user.roles)
		user.enabled = 1
		user.user_type = "Website User"
		user.roles = [row for row in user.roles if row.role != "JCNP Navigator Applicant"]
		if not already_active:
			user.append("roles", {"role": "JCNP Navigator"})
			from jcnp_management.api import generate_jcnp_password
			password = generate_jcnp_password()
			user.new_password = password
		else:
			password = None
		user.save(ignore_permissions=True)

		updates = {"active": 1}
		if not self.verified_by:
			updates["verified_by"] = frappe.session.user
		if not self.verified_on:
			updates["verified_on"] = now_datetime()
		frappe.db.set_value("Navigator Profile", self.name, updates, update_modified=False)
		self.active = 1

		if password:
			from jcnp_management.api import send_jcnp_login_credentials
			send_jcnp_login_credentials(
				email=self.email,
				first_name=self.navigator_name,
				password=password,
				user_type="Navigator",
			)

			from jcnp_management.services.communication_events import account_ready
			account_ready(self, "Navigator", new_account=True)

			from jcnp_management.services.in_app_notifications import navigator_activated
			navigator_activated(self)

	def _disable_navigator_user(self):
		if not self.user or not frappe.db.exists("User", self.user):
			return
		user = frappe.get_doc("User", self.user)
		user.enabled = 0
		user.roles = [row for row in user.roles if row.role != "JCNP Navigator"]
		user.save(ignore_permissions=True)
