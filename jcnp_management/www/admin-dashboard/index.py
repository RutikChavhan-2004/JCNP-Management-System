import frappe


def redirect_to_allowed_portal(roles):
    if "JCNP Student" in roles:
        route = "/desk/student-dashboard"
    elif "JCNP Parent" in roles:
        route = "/desk/parent-dashboard"
    elif "JCNP Navigator" in roles:
        route = "/desk/navigator-dashboard"
    else:
        route = "/jcnp-login"

    frappe.local.flags.redirect_location = route
    raise frappe.Redirect


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/jcnp-login"
        raise frappe.Redirect

    roles = set(frappe.get_roles(frappe.session.user))
    if not roles.intersection({"JCNP Admin", "JCNP Manager", "System Manager"}):
        redirect_to_allowed_portal(roles)

    context.no_cache = 1
    context.show_sidebar = False
    context.can_correct_riasec = bool(roles.intersection({"JCNP Admin", "System Manager"}))
    return context
