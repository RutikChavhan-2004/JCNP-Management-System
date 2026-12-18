"""Assignment emails are queued in the same transaction as the assignment."""

import frappe

from jcnp_management.services.notifications import render_jcnp_email_template


def ensure_templates():
    for role in ("Student", "Parent", "Navigator"):
        name = f"JCNP Navigator Assignment - {role}"
        if frappe.db.exists("Email Template", name):
            continue
        body = """<div style="max-width:620px;padding:24px;font-family:Arial,sans-serif;line-height:1.6">
<h2>Jain Career Navigation Programme</h2>
<p>Dear {{ recipient_name | e }},</p>
<p>A career navigator has been assigned for <strong>{{ student_name | e }}</strong>.</p>
<p><strong>Navigator:</strong> {{ navigator_name | e }}<br>
<strong>Navigator email:</strong> {{ navigator_email | e }}</p>
<p>Open your {{ role | e }} dashboard to view the assignment and counselling sessions.</p>
<p><a href="{{ portal_url | e }}">Open JCNP dashboard</a></p>
<p>Regards,<br>JCNP Programme Team</p></div>"""
        frappe.get_doc({
            "doctype": "Email Template", "name": name,
            "subject": "JCNP navigator assignment for {{ student_name }}",
            "use_html": 1, "response_html": body,
        }).insert(ignore_permissions=True)


def assignment_contacts(assignment):
    student = frappe.get_doc("Student", assignment.student)
    navigator = frappe.get_doc("Navigator Profile", assignment.navigator_profile)
    parent = frappe.get_doc("Parent Profile", student.parent_profile) if student.parent_profile else frappe._dict()
    return student, navigator, [
        ("Student", student.full_name, student.email, student.phone),
        ("Parent", parent.get("first_name") or "Parent", parent.get("email") or student.parent_email, parent.get("mobile_no")),
        ("Navigator", navigator.navigator_name, navigator.email, navigator.mobile_number),
    ]


def notify_assignment(assignment):
    if (
        frappe.flags.get("jcnp_suppress_email")
        or frappe.flags.get("in_import")
        or frappe.flags.get("in_migrate")
    ):
        return

    ensure_templates()
    student, navigator, contacts = assignment_contacts(assignment)
    for role, name, email, phone in contacts:
        if not email:
            frappe.log_error(title="JCNP assignment email missing", message=f"{assignment.name}: no {role} email configured")
            continue
        context = {
            "recipient_name": name or role, "role": role,
            "student_name": student.full_name, "navigator_name": navigator.navigator_name,
            "navigator_email": navigator.email or "", 
            "portal_url": frappe.utils.get_url(f"/desk/{role.lower()}-dashboard"),
        }
        subject, message = render_jcnp_email_template(f"JCNP Navigator Assignment - {role}", context)
        frappe.sendmail(
            recipients=[email.strip().lower()], subject=subject, message=message,
            reference_doctype="Navigator Assignment", reference_name=assignment.name,
            now=False,
        )
    from jcnp_management.services.communication_events import navigator_assignment
    navigator_assignment(assignment)
    from jcnp_management.services.in_app_notifications import navigator_assigned
    navigator_assigned(assignment)
