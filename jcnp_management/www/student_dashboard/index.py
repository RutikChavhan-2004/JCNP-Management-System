import frappe


def get_context(context):
    """Keep the old website URL only as a redirect to the Desk page."""

    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/jcnp-login"
        raise frappe.Redirect

    if "JCNP Student" not in frappe.get_roles(frappe.session.user):
        frappe.throw("You are not authorized as a JCNP Student")

    frappe.local.flags.redirect_location = "/desk/student-dashboard"
    raise frappe.Redirect
