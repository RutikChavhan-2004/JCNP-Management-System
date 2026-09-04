import frappe


def get_context(context):
    """Keep the website URL as a redirect to the Parent Desk page."""

    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/jcnp-login"
        raise frappe.Redirect

    if "JCNP Parent" not in frappe.get_roles(frappe.session.user):
        frappe.throw("You are not authorized as a JCNP Parent")

    frappe.local.flags.redirect_location = "/desk/parent-dashboard"
    raise frappe.Redirect
