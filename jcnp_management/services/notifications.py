"""JCNP email templates and registration notifications.

Transport behavior is preserved; callers own the surrounding transaction.
"""

import frappe


def _email_suppressed():
    return bool(
        frappe.flags.get("jcnp_suppress_email")
        or frappe.flags.get("in_import")
        or frappe.flags.get("in_migrate")
    )


def render_jcnp_email_template(
    template_name,
    context
):

    if not frappe.db.exists(
        "Email Template",
        template_name
    ):
        frappe.throw(
            f"Email Template '{template_name}' was not found."
        )

    template = frappe.get_doc(
        "Email Template",
        template_name
    )

    subject = frappe.render_template(
        template.subject or "",
        context
    )

    template_body = (
        template.response_html
        if template.use_html and template.response_html
        else template.response
    )

    message = frappe.render_template(
        template_body or "",
        context
    )

    return subject, message


def get_parent_consent_email_html():
    """Return email-safe HTML; interactive consent UI lives on the linked page."""

    return """
    <div style="max-width:620px;margin:0 auto;padding:28px;border:1px solid #e4e6e8;border-radius:10px;font-family:Arial,sans-serif;color:#171717;line-height:1.6;">
        <div style="font-size:20px;font-weight:700;color:#1e1b4b;">Jain Career Navigation Programme</div>
        <p>Dear {{ parent_name }},</p>
        <p><strong>{{ student_name }}</strong> has expressed interest in the Jain Career Navigation Programme.</p>
        <p>Please confirm that you are the parent or guardian and provide consent to continue with the programme.</p>
        <p style="margin:26px 0;">
            <a href="{{ consent_link }}" style="display:inline-block;padding:12px 20px;background:#1e1b4b;color:#ffffff;text-decoration:none;border-radius:6px;font-weight:700;">Review &amp; Give Consent</a>
        </p>
        <p style="font-size:13px;color:#6e7276;">This secure one-time link will expire after 48 hours. Student and Parent portal accounts will be prepared after consent is approved.</p>
        <p>Regards,<br><strong>Jain Career Navigation Programme</strong></p>
    </div>
    """


# =============================================================
# SEND PARENT CONSENT EMAIL
# =============================================================

def send_parent_consent_email(
    parent_email,
    parent_name,
    student_name,
    consent_token
):

    if _email_suppressed():
        return

    if not parent_email:
        return

    parent_email = parent_email.strip().lower()

    consent_link = (
        frappe.utils.get_url()
        + "/parent-consent?token="
        + consent_token
    )

    context = {

        "parent_name": parent_name,

        "student_name": student_name,

        "consent_link": consent_link,
    }

    subject, message = render_jcnp_email_template(
        "JCNP Parent Consent",
        context
    )

    frappe.sendmail(
        recipients=[
            parent_email
        ],
        subject=subject,
        message=message,
        now=False
    )


def send_student_interest_confirmation(
    student_email,
    student_name,
    parent_email
):
    """Confirm registration receipt without creating portal credentials yet."""

    if _email_suppressed():
        return

    if not student_email:
        return

    context = {
        "student_name": student_name or "Student",
        "parent_email": parent_email or "your parent/guardian",
    }

    subject = "JCNP registration received"
    message = frappe.render_template(
        """
        <h3>Jain Career Navigation Programme</h3>
        <p>Dear {{ student_name }},</p>
        <p>We have received your interest registration for JCNP.</p>
        <p>A consent request has been sent to <strong>{{ parent_email }}</strong>. Your student portal account will be created after your parent or guardian approves it.</p>
        <p>Regards,<br><strong>Jain Career Navigation Programme</strong></p>
        """,
        context
    )

    frappe.sendmail(
        recipients=[student_email.strip().lower()],
        subject=subject,
        message=message,
        now=False
    )


# =============================================================
# SEND LOGIN CREDENTIALS
# =============================================================

def send_jcnp_login_credentials(
    email,
    first_name,
    password,
    user_type
):

    if _email_suppressed():
        return

    if not email:
        return

    email = email.strip().lower()

    portal_url = (
        frappe.utils.get_url()
        + "/jcnp-login"
    )

    account_type = user_type if user_type in ("Student", "Parent", "Navigator") else "JCNP"

    context = {

        "first_name": first_name or "",

        "account_type": account_type,

        "email": email,

        "password": password,

        "portal_url": portal_url,
    }

    if password:
        subject, message = render_jcnp_email_template(
            "JCNP Portal Login Credentials", context
        )
    else:
        subject = "JCNP portal access is ready"
        message = frappe.render_template(
            """<p>Dear {{ first_name | e }},</p>
            <p>Parent consent has been approved. Your {{ account_type | e }} portal access is ready.</p>
            <p>Login email: {{ email | e }}</p>
            <p>Your existing password is unchanged. Use the Forgot Password option if needed.</p>
            <p><a href="{{ portal_url | e }}">Open JCNP Login</a></p>""",
            context,
        )

    frappe.sendmail(
        recipients=[
            email
        ],
        subject=subject,
        message=message,
        now=False
    )


def send_navigator_application_confirmation(email, first_name):
    """Acknowledge a Navigator application without granting portal access."""

    if _email_suppressed():
        return

    if not email:
        return

    message = frappe.render_template(
        """
        <h3>Jain Career Navigation Programme</h3>
        <p>Dear {{ first_name }},</p>
        <p>We have received your Navigator application.</p>
        <p>The JCNP programme coordinator will verify your profile before student information or the Navigator Dashboard becomes available.</p>
        <p>After approval, your login credentials will be sent to this email address. You will use the same JCNP login page as Students and Parents.</p>
        <p>Regards,<br><strong>Jain Career Navigation Programme</strong></p>
        """,
        {"first_name": first_name or "Navigator"},
    )
    frappe.sendmail(
        recipients=[email.strip().lower()],
        subject="JCNP Navigator application received",
        message=message,
        now=False,
    )
