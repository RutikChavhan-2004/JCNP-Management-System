"""Targeted schema sync; never changes email templates or the transport account."""
import frappe


def execute():
    from frappe.core.doctype.scheduled_job_type.scheduled_job_type import sync_jobs
    from frappe.utils.password import remove_encrypted_password

    frappe.reload_doc("jcnp_management", "doctype", "jcnp_settings")
    frappe.reload_doc("jcnp_management", "doctype", "jcnp_whatsapp_delivery")
    current = {f.fieldname for f in frappe.get_meta("JCNP Settings").fields}
    stored = frappe.db.sql("select field from tabSingles where doctype=%s", ("JCNP Settings",), pluck=True)
    auth_fields = frappe.db.sql("select fieldname from __Auth where doctype=%s and name=%s",
                               ("JCNP Settings", "JCNP Settings"), pluck=True)
    for field in set(stored + auth_fields):
        if field.startswith("whatsapp_") and field not in current:
            frappe.db.delete("Singles", {"doctype": "JCNP Settings", "field": field})
            remove_encrypted_password("JCNP Settings", "JCNP Settings", field)
    if not frappe.db.get_single_value("JCNP Settings", "whatsapp_account"):
        frappe.db.set_single_value("JCNP Settings", "whatsapp_account", "JCNP WhatsApp")
    if not frappe.db.get_single_value("JCNP Settings", "whatsapp_country_code"):
        frappe.db.set_single_value("JCNP Settings", "whatsapp_country_code", "91")
    frappe.clear_cache()
    sync_jobs()
    frappe.db.commit()
    return "JCNP WhatsApp schema and dispatcher synced; transport account and email templates untouched."
