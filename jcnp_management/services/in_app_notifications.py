"""Central JCNP Desk-bell notifications, isolated from business and email flows."""

import hashlib
from functools import wraps
from urllib.parse import quote

import frappe


ADMIN_ROLES = {"JCNP Admin", "JCNP Manager", "System Manager"}
JCNP_NOTIFICATION_DOCTYPES = (
    "Interest Registration",
    "Guardian Consent",
    "Student",
    "Parent Profile",
    "Navigator Profile",
    "Navigator Assignment",
    "MI Assessment",
    "RIASEC Assessment",
    "Career Report",
    "Navigation Session",
)


def _safe_failure():
    try:
        frappe.log_error(
            title="JCNP in-app notification",
            message="A JCNP Desk notification could not be created. The business operation continued.",
        )
    except Exception:
        pass


def isolated(function):
    """Prevent notification lookup/creation failures from escaping to callers."""

    @wraps(function)
    def wrapped(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except Exception:
            _safe_failure()

    return wrapped


def _name(value):
    return quote(str(value or ""), safe="")


def _key(event, user, reference_doctype, reference_name, occurrence=""):
    identity = "\x1f".join(
        str(value or "")
        for value in (event, user, reference_doctype, reference_name, occurrence)
    )
    return "jcnp-" + hashlib.sha256(identity.encode()).hexdigest()


def _sender():
    user = getattr(getattr(frappe, "session", None), "user", None)
    return user if user and user != "Guest" else "Administrator"


def create_notification(
    user,
    *,
    event,
    subject,
    message,
    reference_doctype,
    reference_name,
    link,
    occurrence="",
):
    """Insert one idempotent Notification Log row for an enabled Frappe user."""

    if (
        frappe.flags.get("jcnp_suppress_email")
        or frappe.flags.get("in_import")
        or frappe.flags.get("in_migrate")
    ):
        return

    if not user or user == "Guest":
        return
    savepoint = None
    saved = False
    try:
        savepoint = "jcnp_notice_" + frappe.generate_hash(length=10)
        frappe.db.savepoint(savepoint)
        saved = True
        if not frappe.db.exists("User", user):
            return
        if not frappe.db.get_value("User", user, "enabled"):
            return
        key = _key(event, user, reference_doctype, reference_name, occurrence)
        if frappe.db.exists("Notification Log", key):
            return key
        frappe.get_doc({
            "doctype": "Notification Log",
            "name": key,
            "for_user": user,
            "from_user": _sender(),
            "type": "Alert",
            "email_header": frappe._("New Notification"),
            "subject": subject,
            "email_content": message,
            "document_type": reference_doctype,
            "document_name": reference_name,
            "link": link,
        }).insert(ignore_permissions=True, set_name=key)
        return key
    except Exception:
        if saved:
            try:
                frappe.db.rollback(save_point=savepoint)
            except Exception:
                pass
        _safe_failure()


def notify_users(users, **notification):
    """Notify each distinct user independently so one failure cannot block others."""

    seen = set()
    for user, link in users:
        if not user or user in seen:
            continue
        seen.add(user)
        create_notification(user, link=link, **notification)


def admin_users(exclude_current=True):
    users = frappe.get_all(
        "Has Role",
        filters={"role": ["in", sorted(ADMIN_ROLES)]},
        pluck="parent",
    )
    current = getattr(getattr(frappe, "session", None), "user", None)
    return [
        user for user in dict.fromkeys(users)
        if user != "Guest"
        and (not exclude_current or user != current)
        and frappe.db.get_value("User", user, "enabled")
    ]


def _admins(link):
    return [(user, link) for user in admin_users()]


def _profile_user(doctype, name):
    return frappe.db.get_value(doctype, name, "user") if name else None


@isolated
def interest_registration(registration, consent=None):
    student_name = " ".join(filter(None, [registration.first_name, registration.last_name])) or "Student"
    registration_link = f"/app/interest-registration/{_name(registration.name)}"
    notify_users(
        _admins(registration_link),
        event="interest_registration_submitted",
        subject=f"New JCNP interest registration · {student_name}",
        message=f"A new interest registration was submitted for {student_name}.",
        reference_doctype="Interest Registration",
        reference_name=registration.name,
    )
    if not consent:
        consent_name = frappe.db.get_value(
            "Guardian Consent", {"interest_registration": registration.name}, "name"
        )
        consent = frappe.get_doc("Guardian Consent", consent_name) if consent_name else None
    if consent:
        consent_link = f"/app/guardian-consent/{_name(consent.name)}"
        notify_users(
            _admins(consent_link),
            event="guardian_consent_requested",
            subject=f"Guardian consent requested · {student_name}",
            message=f"A guardian consent request was created for {student_name}.",
            reference_doctype="Guardian Consent",
            reference_name=consent.name,
        )


@isolated
def guardian_consent_approved(consent, student, parent, student_new=False, parent_new=False):
    student_name = student.get("full_name") or "Student"
    consent_link = f"/app/guardian-consent/{_name(consent.name)}"
    recipients = _admins(consent_link)
    recipients.extend([
        (student.get("user"), "/desk/student-dashboard#account"),
        (parent.get("user"), "/desk/parent-dashboard"),
    ])
    notify_users(
        recipients,
        event="guardian_consent_approved",
        subject=f"Guardian consent approved · {student_name}",
        message=f"Guardian consent has been approved for {student_name}.",
        reference_doctype="Guardian Consent",
        reference_name=consent.name,
    )

    onboarding = (
        ("Student", student, student_new, "/desk/student-dashboard#account"),
        ("Parent", parent, parent_new, "/desk/parent-dashboard"),
    )
    for role, profile, is_new, portal_link in onboarding:
        profile_doctype = "Student" if role == "Student" else "Parent Profile"
        admin_link = f"/app/{frappe.scrub(profile_doctype).replace('_', '-')}/{_name(profile.name)}"
        subject = f"{role} {'profile created' if is_new else 'account access ready'} · {student_name}"
        message = (
            f"The {role.lower()} profile and account are ready for {student_name}."
            if is_new else f"{role} account access is ready for {student_name}."
        )
        profile_recipients = _admins(admin_link)
        profile_recipients.append((profile.get("user"), portal_link))
        notify_users(
            profile_recipients,
            event=f"{role.lower()}_onboarding_{'created' if is_new else 'ready'}",
            subject=subject,
            message=message,
            reference_doctype=profile_doctype,
            reference_name=profile.name,
        )


@isolated
def navigator_activated(profile):
    full_name = " ".join(filter(None, [profile.navigator_name, profile.navigator_last_name])) or "Navigator"
    admin_link = f"/app/navigator-profile/{_name(profile.name)}"
    recipients = _admins(admin_link)
    recipients.append((profile.get("user"), "/desk/navigator-dashboard"))
    notify_users(
        recipients,
        event="navigator_activated",
        subject=f"Navigator account activated · {full_name}",
        message=f"The JCNP navigator profile for {full_name} is active and account access is ready.",
        reference_doctype="Navigator Profile",
        reference_name=profile.name,
    )


@isolated
def navigator_assigned(assignment):
    student = frappe.get_doc("Student", assignment.student)
    navigator = frappe.get_doc("Navigator Profile", assignment.navigator_profile)
    parent_user = _profile_user("Parent Profile", student.parent_profile)
    navigator_name = " ".join(filter(None, [navigator.navigator_name, navigator.navigator_last_name])) or "Navigator"
    student_name = student.full_name or "Student"
    admin_link = f"/app/navigator-assignment/{_name(assignment.name)}"
    recipients = _admins(admin_link)
    recipients.extend([
        (student.get("user"), "/desk/student-dashboard#navigator"),
        (parent_user, "/desk/parent-dashboard"),
        (navigator.get("user"), "/desk/navigator-dashboard#students"),
    ])
    notify_users(
        recipients,
        event="navigator_assigned",
        subject=f"Navigator assigned · {student_name}",
        message=f"{navigator_name} has been assigned as the career navigator for {student_name}.",
        reference_doctype="Navigator Assignment",
        reference_name=assignment.name,
        occurrence=f"{assignment.student}:{assignment.navigator_profile}",
    )


@isolated
def assessment_completed(doc, method=None, force=False):
    if doc.assessment_status != "Completed":
        return
    if not force:
        previous = doc.get_doc_before_save()
        if previous and previous.assessment_status == "Completed":
            return
    student = frappe.get_doc("Student", doc.student)
    label = "MI" if doc.doctype == "MI Assessment" else "RIASEC"
    admin_link = f"/app/{frappe.scrub(doc.doctype).replace('_', '-')}/{_name(doc.name)}"
    recipients = _admins(admin_link)
    recipients.append((student.get("user"), "/desk/student-dashboard#career-profile"))
    notify_users(
        recipients,
        event=f"{frappe.scrub(label)}_assessment_completed",
        subject=f"{label} assessment completed · {student.full_name or 'Student'}",
        message=f"{student.full_name or 'The student'} completed the {label} assessment.",
        reference_doctype=doc.doctype,
        reference_name=doc.name,
    )


@isolated
def career_report_ready(doc, method=None):
    if doc.report_status != "Generated" or not doc.report_pdf:
        return
    student = frappe.get_doc("Student", doc.student)
    admin_link = f"/app/career-report/{_name(doc.name)}"
    recipients = _admins(admin_link)
    recipients.append((student.get("user"), "/desk/student-dashboard#career-profile"))
    notify_users(
        recipients,
        event="career_report_ready",
        subject=f"Career report ready · {student.full_name or 'Student'}",
        message=f"The career report for {student.full_name or 'the student'} is ready.",
        reference_doctype="Career Report",
        reference_name=doc.name,
        occurrence=doc.report_version or "",
    )


@isolated
def session_notification(user, session, subject, message):
    """Compatibility entrypoint used by the existing counselling-session flow."""

    if not user:
        return
    roles = set(frappe.get_roles(user))
    if roles.intersection(ADMIN_ROLES):
        link = "/desk/admin-dashboard#sessions"
    elif "JCNP Student" in roles:
        link = "/desk/student-dashboard#sessions"
    else:
        link = "/desk/navigator-dashboard#upcoming"
    return create_notification(
        user,
        event="session:" + subject,
        subject=subject,
        message=message,
        reference_doctype="Navigation Session",
        reference_name=session.name,
        link=link,
        occurrence=session.get("modified") or "",
    )
