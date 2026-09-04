import frappe


def get_context(context):

    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/jcnp-login"
        raise frappe.Redirect

    if "JCNP Student" not in frappe.get_roles(frappe.session.user):
        frappe.throw("You are not authorized as a JCNP Student")

    frappe.local.flags.redirect_location = "/desk/student-dashboard#riasec"
    raise frappe.Redirect
