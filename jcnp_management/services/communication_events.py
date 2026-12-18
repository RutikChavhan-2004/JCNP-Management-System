"""Small adapters for real JCNP events; email and business logic stay independent."""
import frappe
from jcnp_management.services.whatsapp import EVENTS, PROFILE_FIELDS, allowed, isolated, queue_event


@isolated
def registration(doc):
    for role in ("Student", "Parent"):
        queue_event("registration", doc, role, doc.name)
    consent_name = frappe.db.get_value(
        "Guardian Consent", {"interest_registration": doc.name}, "name"
    )
    if consent_name:
        consent = frappe.get_doc("Guardian Consent", consent_name)
        queue_event("consent_request", consent, "Parent", doc.name)


@isolated
def consent_approved(consent, student, parent, student_new=False, parent_new=False):
    for role, recipient in (("Student", student.name), ("Parent", parent.name)):
        queue_event("consent_approved", consent, role, recipient)
    account_ready(student, "Student", student_new)
    account_ready(parent, "Parent", parent_new)


@isolated
def account_ready(profile, role, new_account=False, occurrence=""):
    settings = frappe.get_single("JCNP Settings")
    specific = role.lower() + "_account"
    # A single account-ready message if both the role and generic toggles are ON.
    event = specific if new_account and allowed(settings, specific) else "account_setup"
    queue_event(event, profile, role, profile.name, occurrence=occurrence)


@isolated
def migrated_account(profile_name, role):
    profile = frappe.get_doc(PROFILE_FIELDS[role][0], profile_name)
    account_ready(profile, role, occurrence="migration-account-setup")


@isolated
def navigator_assignment(doc):
    if doc.assignment_status not in ("Assigned", "Active"):
        return
    student = frappe.get_doc("Student", doc.student)
    navigator = frappe.get_doc("Navigator Profile", doc.navigator_profile)
    # Assignment identity changes should notify once; ordinary edits do not.
    occurrence = f"{doc.student}:{doc.navigator_profile}"
    for role, name in (("Student", student.name), ("Parent", student.parent_profile), ("Navigator", navigator.name)):
        queue_event("navigator_assignment", doc, role, name, occurrence=occurrence,
                    detail=f"Your assigned navigator is {navigator.navigator_name}.")


@isolated
def assessment_completed(doc, method=None):
    if doc.assessment_status != "Completed":
        return
    previous = doc.get_doc_before_save()
    if previous and previous.assessment_status == "Completed":
        return
    event = "mi_completed" if doc.doctype == "MI Assessment" else "riasec_completed"
    # The result API's existing recipient is the assessment owner (Student).
    queue_event(event, doc, "Student", doc.student, detail=EVENTS[event][1])


@isolated
def report_ready(doc, method=None):
    if doc.report_status != "Generated" or not doc.report_pdf:
        return
    # Do not re-send on regeneration/routine saves; report version is explicit.
    queue_event("report_ready", doc, "Student", doc.student, occurrence=doc.report_version or "",
                detail="Your career report is ready in your secure JCNP portal.")


@isolated
def session_event(doc, action):
    if action == "proposed_by_student":
        event, roles = "session_proposed", ("Navigator",)
    elif action == "proposed_by_navigator":
        event, roles = "session_proposed", ("Student",)
    elif action == "rescheduled":
        event, roles = "session_rescheduled", ("Student", "Navigator")
    elif action == "admin_cancelled":
        event, roles = "session_cancelled", ("Student", "Navigator")
    elif action in ("navigator_log_updated", "student_log_updated", "admin_log_updated"):
        previous = doc.get_doc_before_save()
        first_completion = action == "navigator_log_updated" and (not previous or previous.status != "Completed")
        event = "session_completed" if first_completion else "session_log_updated"
        roles = {"navigator_log_updated": ("Student",), "student_log_updated": ("Navigator",),
                 "admin_log_updated": ("Student", "Navigator")}[action]
    else:
        event = {"Confirmed": "session_confirmed", "Scheduled": "session_confirmed",
                 "Cancelled": "session_cancelled", "Completed": "session_completed"}.get(doc.status)
        roles = ("Navigator",) if action == "student_response" else ("Student",)
    if not event:
        return  # In Progress has no separate WhatsApp event.
    occurrence = str(doc.modified) if event == "session_log_updated" else ""
    detail = f"{doc.session_date} · {doc.session_mode} · {doc.status}"
    for role in roles:
        recipient = doc.student if role == "Student" else doc.navigator
        queue_event(event, doc, role, recipient, occurrence=occurrence, detail=detail)


@isolated
def session_reminder(doc, label):
    # The scheduler query returns _dict, so use the persisted document as reference.
    session = frappe.get_doc("Navigation Session", doc.name)
    for role, recipient in (("Student", session.student), ("Navigator", session.navigator)):
        queue_event("session_reminder", session, role, recipient, occurrence=label,
                    detail=f"Session {label}: {session.session_date} · {session.session_mode}")
