"""JCNP website authentication routing; Frappe retains password validation."""
import frappe
from werkzeug.routing import RequestRedirect

class PortalRedirect(RequestRedirect):
    code = 302


INTERNAL_ROLES = {"System Manager", "JCNP Admin", "JCNP Manager"}
PORTALS = (
    ("JCNP Student", "/desk/student-dashboard"),
    ("JCNP Parent", "/desk/parent-dashboard"),
    ("JCNP Navigator", "/desk/navigator-dashboard"),
)


def portal_route(user=None):
    user = user or frappe.session.user
    if not user or user in {"Guest", "Administrator"}:
        return None
    roles = set(frappe.get_roles(user))
    if roles & INTERNAL_ROLES:
        return None
    return next((route for role, route in PORTALS if role in roles), None)


@frappe.whitelist(allow_guest=True)
def update_password(new_password, logout_all_sessions=0, key=None, old_password=None):
    from frappe.core.doctype.user.user import update_password as frappe_update_password

    result = frappe_update_password(
        new_password=new_password, logout_all_sessions=logout_all_sessions,
        key=key, old_password=old_password,
    )
    # Invalid/expired keys retain Frappe's error and never become successful resets.
    if key and frappe.local.response.get("http_status_code", 200) < 400 and portal_route():
        frappe.local.login_manager.logout()
        frappe.local.response.pop("redirect_to", None)
        frappe.local.response.pop("home_page", None)
        return "/jcnp-login"
    return result


def before_request():
    path = frappe.request.path.rstrip("/") or "/"
    if path == "/portal-login":
        raise PortalRedirect("/jcnp-login")
    route = portal_route()
    if not route:
        return
    # Calendar buttons perform a full page navigation. Let the native Desk
    # calendar load; Navigation Session's read and query permissions still
    # restrict the sessions visible to each portal user.
    calendar_paths = {
        f"/{prefix}/navigation-session/view/calendar{suffix}"
        for prefix in ("desk", "app")
        for suffix in ("", "/default")
    }
    if path in calendar_paths:
        return
    if route in {"/desk/parent-dashboard", "/desk/navigator-dashboard"}:
        page = route.rsplit("/", 1)[-1]
        if path in {route, f"/app/{page}"}:
            return
        if path == f"/{page}":
            raise PortalRedirect(route)
    if route == "/desk/student-dashboard":
        # Students use the existing Frappe portal pages, not the standalone UI.
        student_pages = {"student-dashboard", "student-mi-assessment", "student-riasec-assessment"}
        if path in {f"/{prefix}/{page}" for prefix in ("desk", "app") for page in student_pages}:
            return
        aliases = {
            "/student-dashboard": route,
            "/student_dashboard": route,
            "/mi-assessment": "/desk/student-mi-assessment",
            "/riasec-assessment": "/desk/student-riasec-assessment",
        }
        if path in aliases:
            raise PortalRedirect(aliases[path])
    if path in {"/login", "/jcnp-login", "/desk", "/app"} or path.startswith(("/desk/", "/app/")):
        raise PortalRedirect(route)



def after_request(response, request):
    route = portal_route()
    if not route or not response.is_json:
        return
    payload = response.get_json()
    if isinstance(payload, dict) and payload.get("message") in ("Logged In", "No App"):
        payload.update(home_page=route, redirect_to=route)
        response.set_data(frappe.as_json(payload))


def website_context(context, role):
    context.no_cache = 1
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/jcnp-login"
        raise frappe.Redirect
    if role not in frappe.get_roles():
        frappe.throw("You are not authorized to access this portal", frappe.PermissionError)
    context.boot = {"csrf_token": frappe.sessions.get_csrf_token()}
    return context
