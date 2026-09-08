import frappe
import secrets
import json

from frappe.utils import add_to_date, cint, escape_html, get_datetime, now_datetime


# =============================================================
# CONSTANTS
# =============================================================

VALID_GENDERS = (
    "Male",
    "Female",
    "Other",
)

DEFAULT_GENDER = "Other"
DEFAULT_DATE_OF_BIRTH = "2010-01-01"
DEFAULT_SCHOOL = "Not Provided"

CONSENT_PENDING = "Pending"
CONSENT_APPROVED = "Approved"
CONSENT_REJECTED = "Rejected"
CONSENT_WITHDRAWN = "Withdrawn"


# =============================================================
# COMMON HELPERS
# =============================================================

def get_current_user():
    user = frappe.session.user

    if not user or user == "Guest":
        frappe.throw("Please login first")

    return user


def get_valid_gender(registration):

    gender = None

    if registration:
        gender = registration.get("gender")

    if gender:
        gender = str(gender).strip()

    if gender in VALID_GENDERS:
        return gender

    return DEFAULT_GENDER


def generate_jcnp_password():

    return (
        secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ")
        + secrets.choice("abcdefghijkmnopqrstuvwxyz")
        + secrets.choice("23456789")
        + secrets.choice("@#$%")
        + secrets.token_urlsafe(8)[:8]
    )


def get_student_name(registration):

    return (
        (registration.first_name or "")
        + " "
        + (registration.last_name or "")
    ).strip()


def get_parent_name(registration):

    return (
        (registration.parent_first_name or "")
        + " "
        + (registration.parent_last_name or "")
    ).strip()


def normalize_indian_phone(value):
    """Store ordinary 10-digit form input in E.164-compatible format."""

    phone = str(value or "").strip().replace(" ", "").replace("-", "")
    if phone.isdigit() and len(phone) == 10:
        return "+91" + phone
    if phone.startswith("91") and phone[2:].isdigit() and len(phone) == 12:
        return "+" + phone
    return phone


def validate_consent_token(token):

    if not token:
        frappe.throw("Consent token is required")

    consent_name = frappe.db.get_value(
        "Guardian Consent",
        {
            "consent_token": token
        },
        "name"
    )

    if not consent_name:
        frappe.throw("Invalid consent link")

    consent = frappe.get_doc(
        "Guardian Consent",
        consent_name
    )

    if consent.token_used:
        frappe.throw(
            "This consent link has already been used"
        )

    if consent.token_expires_on:

        if now_datetime() > get_datetime(
            consent.token_expires_on
        ):
            frappe.throw(
                "This consent link has expired"
            )

    if consent.consent_status != CONSENT_PENDING:
        frappe.throw(
            "Consent has already been processed"
        )

    if not consent.interest_registration:
        frappe.throw(
            "Interest Registration not found"
        )

    return consent


# =============================================================
# GUARDIAN CONSENT PERMISSION QUERY
# =============================================================

def guardian_consent_permission_query(user=None):

    if not user:
        user = frappe.session.user

    if user == "Administrator":
        return ""

    parent_profile = frappe.db.get_value(
        "Parent Profile",
        {
            "user": user
        },
        "name"
    )

    if not parent_profile:
        return "1=0"

    return (
        "`tabGuardian Consent`.`parent_profile` = "
        + frappe.db.escape(parent_profile)
    )


JCNP_ADMIN_ROLES = {"JCNP Admin", "JCNP Manager", "System Manager"}


def _portal_scope(user=None):
    """Resolve portal identities without trusting values supplied by the client."""

    user = user or frappe.session.user
    roles = set(frappe.get_roles(user))
    return frappe._dict({
        "user": user,
        "roles": roles,
        "is_admin": user == "Administrator" or bool(roles.intersection(JCNP_ADMIN_ROLES)),
        "student": frappe.db.get_value("Student", {"user": user}, "name"),
        "parent": frappe.db.get_value("Parent Profile", {"user": user}, "name"),
        "navigator": frappe.db.get_value("Navigator Profile", {"user": user}, "name"),
    })


def _student_scope_condition(doctype, user=None):
    """SQL condition for records that contain a `student` link field."""

    scope = _portal_scope(user)
    if scope.is_admin:
        return ""
    table = f"`tab{doctype}`"
    if scope.student:
        return f"{table}.`student` = {frappe.db.escape(scope.student)}"
    if scope.parent:
        return (
            f"{table}.`student` in (select `name` from `tabStudent` "
            f"where `parent_profile` = {frappe.db.escape(scope.parent)})"
        )
    if scope.navigator:
        return (
            f"{table}.`student` in (select `student` from `tabNavigator Assignment` "
            f"where `navigator_profile` = {frappe.db.escape(scope.navigator)} "
            "and `assignment_status` != 'Cancelled')"
        )
    return "1=0"


def student_permission_query(user=None):
    scope = _portal_scope(user)
    if scope.is_admin:
        return ""
    if scope.student:
        return f"`tabStudent`.`name` = {frappe.db.escape(scope.student)}"
    if scope.parent:
        return f"`tabStudent`.`parent_profile` = {frappe.db.escape(scope.parent)}"
    if scope.navigator:
        return (
            "`tabStudent`.`name` in (select `student` from `tabNavigator Assignment` "
            f"where `navigator_profile` = {frappe.db.escape(scope.navigator)} "
            "and `assignment_status` != 'Cancelled')"
        )
    return "1=0"


def navigation_session_permission_query(user=None):
    scope = _portal_scope(user)
    if scope.is_admin:
        return ""
    if scope.navigator:
        return f"`tabNavigation Session`.`navigator` = {frappe.db.escape(scope.navigator)}"
    return _student_scope_condition("Navigation Session", user)


def mi_assessment_permission_query(user=None):
    return _student_scope_condition("MI Assessment", user)


def riasec_assessment_permission_query(user=None):
    return _student_scope_condition("RIASEC Assessment", user)


def career_report_permission_query(user=None):
    return _student_scope_condition("Career Report", user)


def navigator_assignment_permission_query(user=None):
    scope = _portal_scope(user)
    if scope.is_admin:
        return ""
    if scope.navigator:
        return f"`tabNavigator Assignment`.`navigator_profile` = {frappe.db.escape(scope.navigator)}"
    return _student_scope_condition("Navigator Assignment", user)


def navigator_profile_permission_query(user=None):
    scope = _portal_scope(user)
    if scope.is_admin:
        return ""
    if scope.navigator:
        return f"`tabNavigator Profile`.`name` = {frappe.db.escape(scope.navigator)}"
    student_condition = ""
    if scope.student:
        student_condition = f"a.`student` = {frappe.db.escape(scope.student)}"
    elif scope.parent:
        student_condition = (
            "a.`student` in (select `name` from `tabStudent` "
            f"where `parent_profile` = {frappe.db.escape(scope.parent)})"
        )
    if student_condition:
        return (
            "exists (select 1 from `tabNavigator Assignment` a "
            "where a.`navigator_profile` = `tabNavigator Profile`.`name` "
            f"and {student_condition} and a.`assignment_status` != 'Cancelled')"
        )
    return "1=0"


def jcnp_record_has_permission(doc, user=None, permission_type=None):
    """Protect direct Desk/API document access in addition to list queries."""

    scope = _portal_scope(user)
    if scope.is_admin:
        return True

    doctype = doc.doctype
    student = doc.name if doctype == "Student" else doc.get("student")
    write_actions = {"write", "create", "delete", "submit", "cancel", "amend"}
    if permission_type in write_actions:
        if scope.navigator and doctype == "Navigator Profile":
            return doc.name == scope.navigator
        if scope.navigator and doctype == "Navigation Session":
            return doc.get("navigator") == scope.navigator
        return False

    if doctype == "Navigator Profile":
        if scope.navigator:
            return doc.name == scope.navigator
        filters = {"navigator_profile": doc.name, "assignment_status": ["!=", "Cancelled"]}
        if scope.student:
            filters["student"] = scope.student
        elif scope.parent:
            children = frappe.get_all("Student", filters={"parent_profile": scope.parent}, pluck="name")
            if not children:
                return False
            filters["student"] = ["in", children]
        else:
            return False
        return bool(frappe.db.exists("Navigator Assignment", filters))

    if scope.student:
        return student == scope.student
    if scope.parent:
        return bool(student and frappe.db.exists("Student", {"name": student, "parent_profile": scope.parent}))
    if scope.navigator:
        if doctype == "Navigation Session":
            return doc.get("navigator") == scope.navigator
        if doctype == "Navigator Assignment":
            return doc.get("navigator_profile") == scope.navigator
        return bool(student and frappe.db.exists("Navigator Assignment", {
            "student": student,
            "navigator_profile": scope.navigator,
            "assignment_status": ["!=", "Cancelled"],
        }))
    return False


# =============================================================
# CREATE JCNP USER
# =============================================================

def create_jcnp_user(
    email,
    first_name,
    last_name,
    role
):

    if not email:
        frappe.throw(
            "Email is required to create user"
        )

    email = email.strip().lower()

    # ---------------------------------------------------------
    # Never allow Administrator as JCNP account
    # ---------------------------------------------------------

    if email in (
        "administrator",
        "admin@example.com",
    ):
        frappe.throw(
            "Administrator cannot be used as a JCNP account"
        )

    # ---------------------------------------------------------
    # Existing user
    # ---------------------------------------------------------

    existing_user = frappe.db.get_value(
        "User",
        {
            "email": email
        },
        "name"
    )

    is_new_user = not bool(existing_user)
    account_user_type = (
        "System User" if role in {"JCNP Student", "JCNP Parent"} else "Website User"
    )

    if existing_user:

        if existing_user == "Administrator":
            frappe.throw(
                "Administrator cannot be used as a JCNP account"
            )

        user = frappe.get_doc(
            "User",
            existing_user
        )

        changed = False

        if not user.enabled:
            user.enabled = 1
            changed = True

        if user.user_type != account_user_type:
            user.user_type = account_user_type
            changed = True

        if not user.first_name and first_name:
            user.first_name = first_name
            changed = True

        if not user.last_name and last_name:
            user.last_name = last_name
            changed = True

        if changed:
            user.save(
                ignore_permissions=True
            )

    else:

        user = frappe.get_doc({

            "doctype": "User",

            "email": email,

            "first_name": first_name or "",

            "last_name": last_name or "",

            "enabled": 1,

            "user_type": account_user_type,

            "send_welcome_email": 0,
        })

        user.insert(
            ignore_permissions=True
        )

    # ---------------------------------------------------------
    # Ensure role
    # ---------------------------------------------------------

    has_role = any(
        user_role.role == role
        for user_role in user.roles
    )

    if not has_role:

        user.append(
            "roles",
            {
                "role": role
            }
        )

        user.save(
            ignore_permissions=True
        )

    return {
        "name": user.name,
        "is_new": is_new_user,
    }


# =============================================================
# EMAIL TEMPLATE
# =============================================================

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
        now=True
    )


def send_student_interest_confirmation(
    student_email,
    student_name,
    parent_email
):
    """Confirm registration receipt without creating portal credentials yet."""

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
        now=True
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
        now=True
    )


def send_navigator_application_confirmation(email, first_name):
    """Acknowledge a Navigator application without granting portal access."""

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
        now=True,
    )


# =============================================================
# SUBMIT INTEREST
# =============================================================

def validate_interest_registration(doc, method=None):
    """Apply the same registration rules to API and Web Form submissions."""

    student_email = (doc.email_id or "").strip().lower()
    parent_email = (doc.parent_email_id or "").strip().lower()

    if not student_email:
        frappe.throw("Student email is required.")

    if not parent_email:
        frappe.throw("Parent email is required.")

    if student_email == parent_email:
        frappe.throw("Student and Parent email must be different.")

    duplicate = frappe.db.get_value(
        "Interest Registration",
        {
            "email_id": student_email,
            "status": ["in", ["Pending Consent", "Consent Sent"]],
            "name": ["!=", doc.name or ""],
        },
        "name"
    )

    if duplicate:
        frappe.throw(
            "A registration for this student is already awaiting parent consent."
        )

    doc.email_id = student_email
    doc.parent_email_id = parent_email
    doc.mobile_no = normalize_indian_phone(doc.mobile_no)
    doc.parent_mobile_no = normalize_indian_phone(doc.parent_mobile_no)
    doc.status = doc.status or "Pending Consent"


def process_interest_registration(doc, method=None):
    """Create consent and send one confirmation email to each recipient."""

    consent = create_guardian_consent_token(doc)

    if not consent:
        frappe.throw("Unable to create the guardian consent request.")

    student_name = get_student_name(doc)
    parent_name = get_parent_name(doc)

    send_student_interest_confirmation(
        student_email=doc.email_id,
        student_name=student_name,
        parent_email=doc.parent_email_id
    )

    send_parent_consent_email(
        parent_email=doc.parent_email_id,
        parent_name=parent_name,
        student_name=student_name,
        consent_token=consent.consent_token
    )

    doc.db_set("status", "Consent Sent", update_modified=False)
    doc.status = "Consent Sent"


def configure_jcnp_registration_flow():
    """Retire database-only senders/routes now maintained by app code."""

    interest_web_form = "jcnp-interest-form"
    if frappe.db.exists("Web Form", interest_web_form):
        frappe.db.set_value(
            "Web Form",
            interest_web_form,
            "button_label",
            "Submit",
            update_modified=False,
        )

    # Student and Parent portals use standard Desk Pages. Frappe only permits
    # System Users to enter Desk, so align both roles and all linked accounts.
    for portal_role in ("JCNP Student", "JCNP Parent"):
        if frappe.db.exists("Role", portal_role):
            frappe.db.set_value(
                "Role", portal_role, "desk_access", 1, update_modified=False
            )

    portal_users = set(
        frappe.get_all("Student", filters={"user": ["is", "set"]}, pluck="user")
    )
    portal_users.update(
        frappe.get_all("Parent Profile", filters={"user": ["is", "set"]}, pluck="user")
    )
    for portal_user in portal_users:
        if frappe.db.exists("User", portal_user):
            current_user_type = frappe.db.get_value("User", portal_user, "user_type")
            if current_user_type != "System User":
                frappe.db.set_value(
                    "User", portal_user, "user_type", "System User", update_modified=False
                )
                # Session data stores user_type at login time. Invalidate sessions
                # created while this account was still a Website User.
                from frappe.sessions import clear_sessions

                clear_sessions(user=portal_user, force=True)

    legacy_notification = "JCNP Parent Consent Invitation"
    if frappe.db.exists("Notification", legacy_notification):
        frappe.db.set_value(
            "Notification",
            legacy_notification,
            "enabled",
            0,
            update_modified=False
        )

    legacy_web_page = frappe.db.get_value(
        "Web Page",
        {"route": "parent-consent"},
        "name"
    )
    if legacy_web_page:
        frappe.db.set_value(
            "Web Page",
            legacy_web_page,
            "published",
            0,
            update_modified=False
        )

    parent_template = "JCNP Parent Consent"
    if frappe.db.exists("Email Template", parent_template):
        frappe.db.set_value(
            "Email Template",
            parent_template,
            {
                "subject": "JCNP Parent Consent Required",
                "use_html": 1,
                "response_html": get_parent_consent_email_html(),
            },
            update_modified=False
        )


def configure_parent_desk_portal():
    """Move only linked Parent accounts to the native Parent Desk portal."""

    if frappe.db.exists("Role", "JCNP Parent"):
        frappe.db.set_value(
            "Role", "JCNP Parent", "desk_access", 1, update_modified=False
        )

    updated_users = []
    parent_users = set(
        frappe.get_all(
            "Parent Profile", filters={"user": ["is", "set"]}, pluck="user"
        )
    )
    for parent_user in parent_users:
        if not frappe.db.exists("User", parent_user):
            continue
        if frappe.db.get_value("User", parent_user, "user_type") == "System User":
            continue

        frappe.db.set_value(
            "User", parent_user, "user_type", "System User", update_modified=False
        )
        from frappe.sessions import clear_sessions

        clear_sessions(user=parent_user, force=True)
        updated_users.append(parent_user)

    frappe.db.commit()
    return {"updated_users": updated_users, "count": len(updated_users)}

@frappe.whitelist(allow_guest=True)
def submit_interest(
    student_first_name,
    student_last_name,
    student_email,
    student_class,
    student_city,
    student_mobile,
    parent_first_name,
    parent_last_name,
    parent_email,
    parent_mobile
):

    student_email = (
        student_email or ""
    ).strip().lower()

    parent_email = (
        parent_email or ""
    ).strip().lower()

    if not student_email:
        frappe.throw(
            "Student email is required."
        )

    if not parent_email:
        frappe.throw(
            "Parent email is required."
        )

    if student_email == parent_email:
        frappe.throw(
            "Student and Parent email must be different."
        )

    # ---------------------------------------------------------
    # Create Interest Registration
    # ---------------------------------------------------------

    interest_registration = frappe.get_doc({

        "doctype": "Interest Registration",

        "first_name": student_first_name,

        "last_name": student_last_name,

        "email_id": student_email,

        "class": student_class,

        "city": student_city,

        "mobile_no": student_mobile,

        "parent_first_name": parent_first_name,

        "parent_last_name": parent_last_name,

        "parent_email_id": parent_email,

        "parent_mobile_no": parent_mobile,

        "status": "Pending Consent",
    })

    interest_registration.insert(
        ignore_permissions=True
    )

    consent_name = frappe.db.get_value(
        "Guardian Consent",
        {"interest_registration": interest_registration.name},
        "name"
    )

    consent = frappe.get_doc("Guardian Consent", consent_name)

    frappe.db.commit()

    return {

        "success": True,

        "message":
            (
                "Interest submitted successfully. "
                "Consent email has been sent to the parent."
            ),

        "interest_registration":
            interest_registration.name,

        "guardian_consent":
            consent.name,

        "status":
            interest_registration.status,

        "consent_link":
            (
                frappe.utils.get_url()
                + "/parent-consent?token="
                + consent.consent_token
            ),
    }


# =============================================================
# CREATE GUARDIAN CONSENT TOKEN
# =============================================================

def create_guardian_consent_token(
    doc,
    method=None
):

    if not doc:
        return

    existing = frappe.db.exists(
        "Guardian Consent",
        {
            "interest_registration": doc.name
        }
    )

    if existing:
        return frappe.get_doc(
            "Guardian Consent",
            existing
        )

    token = secrets.token_urlsafe(32)

    consent = frappe.get_doc({

        "doctype": "Guardian Consent",

        "interest_registration": doc.name,

        "consent_version": "V1.0",

        "consent_status": CONSENT_PENDING,

        "consent_token": token,

        "token_expires_on":
            add_to_date(
                now_datetime(),
                hours=48
            ),

        "token_used": 0,
    })

    consent.insert(
        ignore_permissions=True
    )

    return consent


# =============================================================
# GET GUARDIAN CONSENT
# =============================================================

@frappe.whitelist(allow_guest=True)
def get_guardian_consent(token):

    consent = validate_consent_token(token)

    registration = frappe.get_doc(
        "Interest Registration",
        consent.interest_registration
    )

    student_email = (registration.email_id or "").strip().lower()
    parent_email = (registration.parent_email_id or "").strip().lower()

    if student_email == parent_email:
        frappe.throw(
            "Student and Parent email must be different before consent can be approved."
        )

    student_name = get_student_name(
        registration
    )

    parent_name = get_parent_name(
        registration
    )

    return {

        "success": True,

        "student_name": student_name,

        "student_email":
            registration.email_id,

        "student_class":
            registration.get("class"),

        "student_city":
            registration.city,

        "parent_name": parent_name,

        "parent_email":
            registration.parent_email_id,

        "consent":
            consent.name,

        "status":
            consent.consent_status,

        "expires_on":
            consent.token_expires_on,
    }


# =============================================================
# CREATE / GET PARENT PROFILE
# =============================================================

def get_or_create_parent_profile(
    registration
):

    parent_email = (
        registration.parent_email_id
        or ""
    ).strip().lower()

    if not parent_email:
        frappe.throw(
            "Parent email is missing"
        )

    # ---------------------------------------------------------
    # Find by user first
    # ---------------------------------------------------------

    parent_user_name = frappe.db.get_value(
        "User",
        {
            "email": parent_email
        },
        "name"
    )

    if parent_user_name == "Administrator":
        frappe.throw(
            "Parent email cannot be Administrator email. "
            "Please use a separate parent email address."
        )

    # ---------------------------------------------------------
    # Find existing Parent Profile
    # ---------------------------------------------------------

    existing_parent = frappe.db.get_value(
        "Parent Profile",
        {
            "email": parent_email
        },
        "name"
    )

    if existing_parent:

        parent = frappe.get_doc(
            "Parent Profile",
            existing_parent
        )

        changed = False

        if not parent.first_name:
            parent.first_name = (
                registration.parent_first_name
            )
            changed = True

        if not parent.last_name:
            parent.last_name = (
                registration.parent_last_name
            )
            changed = True

        if not parent.mobile_no:
            parent.mobile_no = (
                normalize_indian_phone(
                    registration.parent_mobile_no
                )
            )
            changed = True

        if not parent.relationship:
            parent.relationship = "Guardian"
            changed = True

        if (
            parent_user_name
            and not parent.user
        ):
            parent.user = parent_user_name
            changed = True

        if changed:
            parent.save(
                ignore_permissions=True
            )

    else:

        parent = frappe.get_doc({

            "doctype": "Parent Profile",

            "first_name":
                registration.parent_first_name,

            "last_name":
                registration.parent_last_name,

            "email":
                parent_email,

            "mobile_no":
                normalize_indian_phone(
                    registration.parent_mobile_no
                ),

            "relationship":
                "Guardian",

        })

        if parent_user_name:
            parent.user = parent_user_name

        parent.insert(
            ignore_permissions=True
        )

    return parent


# =============================================================
# CREATE / GET STUDENT
# =============================================================

def get_or_create_student(
    registration,
    parent
):

    student_email = (
        registration.email_id
        or ""
    ).strip().lower()

    if not student_email:
        frappe.throw(
            "Student email is missing"
        )

    student_full_name = (
        (registration.first_name or "")
        + " "
        + (registration.last_name or "")
    ).strip()

    student_gender = get_valid_gender(
        registration
    )

    existing_student = frappe.db.get_value(
        "Student",
        {
            "email": student_email
        },
        "name"
    )

    if existing_student:

        student = frappe.get_doc(
            "Student",
            existing_student
        )

        student.parent_profile = parent.name

        if not student.full_name:
            student.full_name = student_full_name

        if not student.last_name:
            student.last_name = (
                registration.last_name
            )

        if not student.email:
            student.email = student_email

        if not student.get("class"):
            student.set(
                "class",
                registration.get("class")
            )

        if not student.city:
            student.city = registration.city

        if not student.phone:
            student.phone = normalize_indian_phone(
                registration.mobile_no
            )

        if not student.parent_email:
            student.parent_email = (
                parent.email
            )

        if not student.date_of_birth:
            student.date_of_birth = (
                DEFAULT_DATE_OF_BIRTH
            )

        if not student.school:
            student.school = DEFAULT_SCHOOL

        if (
            not student.gender
            or student.gender not in VALID_GENDERS
        ):
            student.gender = student_gender

        student.save(
            ignore_permissions=True
        )

    else:

        student = frappe.get_doc({

            "doctype": "Student",

            "full_name":
                student_full_name,

            "last_name":
                registration.last_name,

            "email":
                student_email,

            "phone":
                normalize_indian_phone(
                    registration.mobile_no
                ),

            "class":
                registration.get("class"),

            "city":
                registration.city,

            "parent_email":
                parent.email,

            "date_of_birth":
                DEFAULT_DATE_OF_BIRTH,

            "gender":
                student_gender,

            "school":
                DEFAULT_SCHOOL,

            "parent_profile":
                parent.name,
        })

        student.insert(
            ignore_permissions=True
        )

    return student


# =============================================================
# GIVE GUARDIAN CONSENT
# =============================================================

@frappe.whitelist(allow_guest=True)
def give_guardian_consent(
    token,
    assessment_participation=1,
    report_generation=1,
    share_report_with_navigator=1,
    anonymised_programme_statistics=1
):

    # ---------------------------------------------------------
    # Validate token
    # ---------------------------------------------------------

    consent = validate_consent_token(token)

    registration = frappe.get_doc(
        "Interest Registration",
        consent.interest_registration
    )

    student_email = (registration.email_id or "").strip().lower()
    parent_email = (registration.parent_email_id or "").strip().lower()

    if student_email == parent_email:
        frappe.throw(
            "Student and Parent email must be different before consent can be approved."
        )

    # ---------------------------------------------------------
    # Parent Profile
    # ---------------------------------------------------------

    parent = get_or_create_parent_profile(
        registration
    )

    # ---------------------------------------------------------
    # Student
    # ---------------------------------------------------------

    student = get_or_create_student(
        registration,
        parent
    )

    # ---------------------------------------------------------
    # Student User
    # ---------------------------------------------------------

    student_account = create_jcnp_user(

        email=registration.email_id,

        first_name=registration.first_name,

        last_name=registration.last_name,

        role="JCNP Student"
    )

    student_user = student_account["name"]
    student_password = None

    if student_account["is_new"]:
        student_password = generate_jcnp_password()
        student_user_doc = frappe.get_doc("User", student_user)
        student_user_doc.new_password = student_password
        student_user_doc.save(ignore_permissions=True)

    if student.user != student_user:

        student.user = student_user

        student.save(
            ignore_permissions=True
        )

    # ---------------------------------------------------------
    # Parent User
    # ---------------------------------------------------------

    parent_account = create_jcnp_user(

        email=registration.parent_email_id,

        first_name=registration.parent_first_name,

        last_name=registration.parent_last_name,

        role="JCNP Parent"
    )

    parent_user = parent_account["name"]
    parent_password = None

    if parent_account["is_new"]:
        parent_password = generate_jcnp_password()
        parent_user_doc = frappe.get_doc("User", parent_user)
        parent_user_doc.new_password = parent_password
        parent_user_doc.save(ignore_permissions=True)

    if parent.user != parent_user:

        parent.user = parent_user

        parent.save(
            ignore_permissions=True
        )

    # ---------------------------------------------------------
    # SAVE CONSENT
    # ---------------------------------------------------------
    #
    # IMPORTANT:
    # NEVER use "Given".
    #
    # DocType allowed values:
    # Pending
    # Approved
    # Rejected
    # Withdrawn
    #
    # ---------------------------------------------------------

    consent.student = student.name

    consent.parent_profile = parent.name

    consent.consent_status = CONSENT_APPROVED

    consent.consent_date = now_datetime()

    consent.token_used = 1

    # Optional consent scope fields
    # Only set them if fields exist in the DocType.

    if consent.meta.has_field(
        "assessment_participation"
    ):
        consent.assessment_participation = (
            1 if str(
                assessment_participation
            ) in ["1", "true", "True"] else 0
        )

    if consent.meta.has_field(
        "report_generation"
    ):
        consent.report_generation = (
            1 if str(
                report_generation
            ) in ["1", "true", "True"] else 0
        )

    if consent.meta.has_field(
        "share_report_with_navigator"
    ):
        consent.share_report_with_navigator = (
            1 if str(
                share_report_with_navigator
            ) in ["1", "true", "True"] else 0
        )

    if consent.meta.has_field(
        "anonymised_programme_statistics"
    ):
        consent.anonymised_programme_statistics = (
            1 if str(
                anonymised_programme_statistics
            ) in ["1", "true", "True"] else 0
        )

    if consent.meta.has_field("consent_ip"):
        consent.consent_ip = (
            frappe.local.request_ip
            if getattr(
                frappe.local,
                "request_ip",
                None
            )
            else ""
        )

    if consent.meta.has_field("consent_user_agent"):

        user_agent = ""

        if getattr(
            frappe.local,
            "request",
            None
        ):
            user_agent = (
                frappe.local.request.headers.get(
                    "User-Agent",
                    ""
                )
            )

        consent.consent_user_agent = (
            user_agent
        )

    consent.save(
        ignore_permissions=True
    )

    # ---------------------------------------------------------
    # Registration status
    # ---------------------------------------------------------

    registration.status = (
        "Consent Received"
    )

    registration.save(
        ignore_permissions=True
    )

    frappe.db.commit()

    # ---------------------------------------------------------
    # Login emails
    # ---------------------------------------------------------

    send_jcnp_login_credentials(
        email=registration.email_id,
        first_name=registration.first_name,
        password=student_password,
        user_type="Student"
    )
    send_jcnp_login_credentials(
        email=registration.parent_email_id,
        first_name=registration.parent_first_name,
        password=parent_password,
        user_type="Parent"
    )

    frappe.db.commit()

    # ---------------------------------------------------------
    # RETURN
    # ---------------------------------------------------------

    return {

        "success": True,

        "message":
            (
                "Guardian consent given successfully. "
                "Student and Parent portal access is ready. "
                "Login emails have been sent to the Student and Parent. New accounts receive credentials; existing accounts keep their current password."
            ),

        "consent":
            consent.name,

        "status":
            consent.consent_status,

        "student":
            student.name,

        "parent_profile":
            parent.name,

        "student_user":
            student_user,

        "parent_user":
            parent_user,

        "student_login_email":
            registration.email_id,

        "parent_login_email":
            registration.parent_email_id,

        "student_account_created":
            student_account["is_new"],

        "parent_account_created":
            parent_account["is_new"],
    }


# =============================================================
# SUBMIT GUARDIAN CONSENT
# =============================================================
#
# This is the function your parent-consent frontend can call.
#
# It internally calls give_guardian_consent().
#
# IMPORTANT:
# Status will be "Approved", NOT "Given".
#
# =============================================================

@frappe.whitelist(allow_guest=True)
def submit_guardian_consent(
    token,
    assessment_participation=1,
    report_generation=1,
    share_report_with_navigator=1,
    anonymised_programme_statistics=1
):

    return give_guardian_consent(

        token=token,

        assessment_participation=(
            assessment_participation
        ),

        report_generation=(
            report_generation
        ),

        share_report_with_navigator=(
            share_report_with_navigator
        ),

        anonymised_programme_statistics=(
            anonymised_programme_statistics
        )
    )


# =============================================================
# DECLINE GUARDIAN CONSENT
# =============================================================

@frappe.whitelist(allow_guest=True)
def decline_guardian_consent(token):

    consent = validate_consent_token(token)

    consent.consent_status = (
        CONSENT_REJECTED
    )

    consent.consent_date = now_datetime()

    consent.token_used = 1

    consent.save(
        ignore_permissions=True
    )

    if consent.interest_registration:

        frappe.db.set_value(
            "Interest Registration",
            consent.interest_registration,
            "status",
            "Rejected"
        )

    frappe.db.commit()

    return {

        "success": True,

        "message":
            "Guardian consent declined successfully",

        "consent":
            consent.name,

        "status":
            consent.consent_status,
    }


# =============================================================
# PARENT DASHBOARD
# =============================================================

@frappe.whitelist()
def get_parent_dashboard():
    """Return data for every child owned by the logged-in parent."""

    user = get_current_user()
    if "JCNP Parent" not in frappe.get_roles(user):
        frappe.throw("You are not authorized to access the parent dashboard")

    parent_fields = [
        "name", "first_name", "last_name", "email", "mobile_no", "user",
        "preferred_language", "relationship", "city",
    ]
    parent_profile = frappe.db.get_value(
        "Parent Profile", {"user": user}, parent_fields, as_dict=True
    )

    if not parent_profile:
        user_email = (frappe.db.get_value("User", user, "email") or user).strip().lower()
        parent_profile = frappe.db.get_value(
            "Parent Profile", {"email": user_email}, parent_fields, as_dict=True
        )

    if not parent_profile:
        frappe.throw("Parent Profile not found for this user")

    parent_profile["full_name"] = " ".join(
        value for value in [parent_profile.first_name, parent_profile.last_name] if value
    ).strip() or "Parent"

    # The parent identity is resolved above from frappe.session.user. There is no
    # frontend-provided student filter: every child must match this parent profile.
    students = frappe.get_all(
        "Student",
        filters={"parent_profile": parent_profile.name},
        fields=[
            "name", "full_name", "last_name", "class", "school", "city",
            "status", "creation", "parent_profile",
        ],
        order_by="creation asc",
    )

    children = []
    attention_items = []

    for student in students:
        mi = frappe.db.get_value(
            "MI Assessment",
            {"student": student.name},
            [
                "name", "assessment_status", "started_on", "completed_on",
                "linguistic_percentage", "logical_mathematical_percentage",
                "spatial_percentage", "bodily_kinesthetic_percentage",
                "musical_percentage", "interpersonal_percentage",
                "intrapersonal_percentage", "naturalistic_percentage",
            ],
            as_dict=True,
            order_by="creation desc",
        ) or frappe._dict({"name": None, "assessment_status": "Not Started"})
        riasec = frappe.db.get_value(
            "RIASEC Assessment",
            {"student": student.name},
            [
                "name", "assessment_status", "started_on", "completed_on",
                "holland_code", "realistic_percentage",
                "investigative_percentage", "artistic_percentage",
                "social_percentage", "enterprising_percentage",
                "conventional_percentage",
            ],
            as_dict=True,
            order_by="creation desc",
        ) or frappe._dict({"name": None, "assessment_status": "Not Started"})

        mi_questions = frappe.db.count(
            "MI Assessment Item", {"parent": mi.name, "parenttype": "MI Assessment"}
        ) if mi.name else 0
        riasec_questions = frappe.db.count(
            "RIASEC Assessment Item",
            {"parent": riasec.name, "parenttype": "RIASEC Assessment"},
        ) if riasec.name else 0

        consent = frappe.db.get_value(
            "Guardian Consent",
            {"student": student.name, "parent_profile": parent_profile.name},
            [
                "name", "consent_status", "consent_date", "consented_on",
                "assessment_participation", "report_generation",
                "share_report_with_navigator", "contact_by_navigator",
                "anonymised_programme_statistics",
            ],
            as_dict=True,
            order_by="creation desc",
        ) or frappe._dict({"name": None, "consent_status": CONSENT_PENDING})

        report = frappe.db.get_value(
            "Career Report",
            {"student": student.name},
            [
                "name", "report_status", "generated_on", "holland_code",
                "profile_summary", "report_pdf", "report_version",
            ],
            as_dict=True,
            order_by="creation desc",
        )
        report_ready = bool(report and report.report_status == "Generated")

        mi_domains = [
            ("Linguistic", "linguistic_percentage"),
            ("Logical-Mathematical", "logical_mathematical_percentage"),
            ("Spatial", "spatial_percentage"),
            ("Bodily-Kinesthetic", "bodily_kinesthetic_percentage"),
            ("Musical", "musical_percentage"),
            ("Interpersonal", "interpersonal_percentage"),
            ("Intrapersonal", "intrapersonal_percentage"),
            ("Naturalistic", "naturalistic_percentage"),
        ]
        intelligences = sorted(
            [
                {
                    "name": label,
                    "percentage": float(mi.get(field) or 0),
                    "score": round(float(mi.get(field) or 0) / 25, 2),
                }
                for label, field in mi_domains
            ],
            key=lambda item: item["percentage"],
            reverse=True,
        ) if mi.name else []

        riasec_domains = [
            ("Realistic", "R", "realistic_percentage"),
            ("Investigative", "I", "investigative_percentage"),
            ("Artistic", "A", "artistic_percentage"),
            ("Social", "S", "social_percentage"),
            ("Enterprising", "E", "enterprising_percentage"),
            ("Conventional", "C", "conventional_percentage"),
        ]
        interests = sorted(
            [
                {
                    "name": label,
                    "code": code,
                    "percentage": float(riasec.get(field) or 0),
                    "score": round(float(riasec.get(field) or 0) / 25, 2),
                }
                for label, code, field in riasec_domains
            ],
            key=lambda item: item["percentage"],
            reverse=True,
        ) if riasec.name else []

        assignment = frappe.db.get_value(
            "Navigator Assignment",
            {"student": student.name, "assignment_status": ["!=", "Cancelled"]},
            ["name", "navigator_profile", "assignment_status", "assigned_on"],
            as_dict=True,
            order_by="creation desc",
        )
        navigator = None
        if assignment and assignment.navigator_profile:
            navigator = frappe.db.get_value(
                "Navigator Profile",
                assignment.navigator_profile,
                [
                    "name", "navigator_name", "navigator_last_name", "email",
                    "mobile_number", "qualification", "specialization", "city",
                    "languages", "availability", "status", "active",
                    "years_of_experience", "hours_per_month",
                    "preferred_student_age_group", "verified_by", "verified_on",
                ],
                as_dict=True,
            )
            if navigator:
                navigator["assignment_status"] = assignment.assignment_status
                navigator["assigned_on"] = assignment.assigned_on
                navigator["students_guided"] = frappe.db.count(
                    "Navigator Assignment",
                    {
                        "navigator_profile": assignment.navigator_profile,
                        "assignment_status": ["!=", "Cancelled"],
                    },
                )

        sessions = frappe.get_all(
            "Navigation Session",
            filters={"student": student.name},
            fields=[
                "name", "navigator", "session_date", "start_time", "end_time",
                "session_mode", "status", "follow_up_required", "follow_up_date",
            ],
            order_by="session_date asc",
        )

        child = {
            "student": student,
            "assessment_status": {
                "mi": {
                    "name": mi.name,
                    "status": mi.assessment_status,
                    "started_on": mi.started_on,
                    "completed_on": mi.completed_on,
                    "question_count": mi_questions,
                },
                "riasec": {
                    "name": riasec.name,
                    "status": riasec.assessment_status,
                    "started_on": riasec.started_on,
                    "completed_on": riasec.completed_on,
                    "question_count": riasec_questions,
                    "holland_code": riasec.holland_code,
                },
            },
            "career_profile": {
                "name": report.name if report else None,
                "status": report.report_status if report else "Not Generated",
                "ready": report_ready,
                "generated_on": report.generated_on if report else None,
                "holland_code": report.holland_code if report else riasec.holland_code,
                "summary": report.profile_summary if report else None,
                "pdf_url": report.report_pdf if report else None,
                "version": report.report_version if report else None,
                "intelligences": intelligences,
                "interests": interests,
            },
            "consent_status": consent,
            "navigator": navigator,
            "sessions": sessions,
        }
        children.append(child)

        for assessment_key, assessment_label, assessment in [
            ("mi", "MI", child["assessment_status"]["mi"]),
            ("riasec", "RIASEC", child["assessment_status"]["riasec"]),
        ]:
            if assessment["status"] != "Completed":
                attention_items.append({
                    "type": "assessment",
                    "student": student.name,
                    "student_name": student.full_name,
                    "assessment": assessment_key,
                    "title": (
                        f"{student.full_name} has not started the {assessment_label} assessment"
                        if assessment["status"] == "Not Started"
                        else f"{student.full_name} has not completed the {assessment_label} assessment"
                    ),
                    "status": assessment["status"],
                    "started_on": assessment.get("started_on"),
                    "question_count": assessment["question_count"],
                    "action": "reminder",
                })

        if consent.consent_status != CONSENT_APPROVED:
            attention_items.append({
                "type": "consent",
                "student": student.name,
                "student_name": student.full_name,
                "title": f"Consent for {student.full_name} is {consent.consent_status.lower()}",
                "status": consent.consent_status,
                "date": consent.get("consent_date") or consent.get("consented_on"),
                "action": "review",
            })

        if report and report.report_status == "Failed":
            attention_items.append({
                "type": "report",
                "student": student.name,
                "student_name": student.full_name,
                "title": f"The career report for {student.full_name} could not be generated",
                "status": report.report_status,
                "action": "review",
            })

    child_count = len(children)
    report_ready_count = sum(1 for child in children if child["career_profile"]["ready"])
    pending_assessment_count = sum(
        1 for child in children
        if child["assessment_status"]["mi"]["status"] != "Completed"
        or child["assessment_status"]["riasec"]["status"] != "Completed"
    )
    child_word = "child" if child_count == 1 else "children"
    profile_word = "profile is" if report_ready_count == 1 else "profiles are"
    summary = f"{child_count} {child_word} enrolled. "
    summary += (
        f"{report_ready_count} career {profile_word} ready to read"
        if report_ready_count
        else "No career reports are ready yet"
    )
    summary += (
        f"; {pending_assessment_count} {'child has' if pending_assessment_count == 1 else 'children have'} assessments pending."
        if pending_assessment_count
        else "; all available assessments are complete."
    )

    first_child = children[0] if children else None
    return {
        "success": True,
        "account_type": "Parent",
        "parent": parent_profile,
        "children": children,
        "attention_items": attention_items,
        "summary": summary,
        "counts": {
            "children": child_count,
            "reports_ready": report_ready_count,
            "children_with_pending_assessments": pending_assessment_count,
        },
        # Preserve original keys used by the shared portal router.
        "parent_name": parent_profile.full_name,
        "parent_email": parent_profile.email,
        "parent_profile": parent_profile.name,
        "student": first_child["student"].name if first_child else None,
        "student_name": first_child["student"].full_name if first_child else None,
        "student_class": first_child["student"].get("class") if first_child else None,
        "student_city": first_child["student"].city if first_child else None,
        "consent_status": (
            first_child["consent_status"].consent_status if first_child else CONSENT_PENDING
        ),
    }


# =============================================================
# GET CURRENT STUDENT
# =============================================================

@frappe.whitelist()
def get_current_student():

    user = frappe.session.user

    roles = frappe.get_roles(user)

    if "JCNP Student" not in roles:
        frappe.throw("You are not authorized as a JCNP Student")

    student_name = frappe.db.get_value(
        "Student",
        {"user": user},
        "name"
    )

    if not student_name:
        user_email = (
            frappe.db.get_value("User", user, "email")
            or user
        )

        student_name = frappe.db.get_value(
            "Student",
            {"email": user_email.strip().lower()},
            "name"
        )

    if not student_name:
        frappe.throw("Student Profile not found")

    return frappe.db.get_value(
        "Student",
        student_name,
        [
            "name",
            "full_name",
            "last_name",
            "class",
            "school",
            "email",
            "phone",
            "city",
            "parent_profile",
            "status"
        ],
        as_dict=True
    )


def get_current_student_id():
    """Return the current Student document name without changing the public API."""

    student = get_current_student()
    return student.name if hasattr(student, "name") else student


def _generate_career_report_if_ready(student, force=False):
    """Generate the supplied v1.1 PDF after both assessments are complete."""

    from jcnp_management.career_report_service import generate_and_attach_career_report

    try:
        report = generate_and_attach_career_report(student, force=force)
        if not report:
            return None
        return {
            "name": report.name,
            "status": report.report_status,
            "pdf_url": report.report_pdf,
            "version": report.report_version,
        }
    except Exception:
        frappe.log_error(
            title=f"Career Report generation failed for {student}",
            message=frappe.get_traceback(),
        )
        return {"status": "Failed"}


@frappe.whitelist()
def generate_career_report(student=None, force=0):
    """Manually regenerate the automatic report for a student when authorized."""

    user = get_current_user()
    roles = set(frappe.get_roles(user))
    if student:
        if not roles.intersection({"JCNP Admin", "JCNP Manager", "System Manager"}):
            current_student = get_current_student_id() if "JCNP Student" in roles else None
            if current_student != student:
                frappe.throw("You are not authorized to generate this student's report")
    else:
        student = get_current_student_id()

    result = _generate_career_report_if_ready(student, force=bool(int(force or 0)))
    if not result:
        frappe.throw("Both MI and RIASEC assessments must be completed before generating the report")
    frappe.db.commit()
    return {"success": result.get("status") == "Generated", "report": result}


def populate_assessment_questions(assessment):
    """Populate an empty assessment from a saved template or bundled question bank."""

    if assessment.assessment_items:
        return len(assessment.assessment_items)

    if assessment.doctype == "MI Assessment":
        row_fields = ("mi_assessment_item", "domain")
    elif assessment.doctype == "RIASEC Assessment":
        row_fields = ("question", "domain")
    else:
        frappe.throw("Unsupported assessment type")

    filters = {"name": ["!=", assessment.name or ""]}
    template_names = frappe.get_all(
        assessment.doctype,
        filters={**filters, "assessment_status": "Completed"},
        pluck="name",
        order_by="creation asc",
    )
    if not template_names:
        template_names = frappe.get_all(
            assessment.doctype,
            filters=filters,
            pluck="name",
            order_by="creation asc",
        )

    for template_name in template_names:
        template = frappe.get_doc(assessment.doctype, template_name)
        if not template.assessment_items:
            continue

        for template_row in template.assessment_items:
            assessment.append(
                "assessment_items",
                {fieldname: template_row.get(fieldname) for fieldname in row_fields},
            )
        return len(assessment.assessment_items)

    question_bank = {
        "MI Assessment": (
            "mi_assessment_item.json",
            "MI Assessment Item",
        ),
        "RIASEC Assessment": (
            "riasec_assessment_item.json",
            "RIASEC Assessment Item",
        ),
    }
    filename, child_doctype = question_bank[assessment.doctype]
    bank_path = frappe.get_app_path("jcnp_management", "fixtures", filename)

    with open(bank_path, encoding="utf-8") as bank_file:
        bundled_questions = json.load(bank_file)

    for question in bundled_questions:
        if question.get("doctype") != child_doctype:
            continue
        assessment.append(
            "assessment_items",
            {fieldname: question.get(fieldname) for fieldname in row_fields},
        )

    if assessment.assessment_items:
        return len(assessment.assessment_items)

    frappe.throw(f"No {assessment.doctype} question template is available")


# =============================================================

# =============================================================

@frappe.whitelist()
def get_student_dashboard():
    """Return the logged-in student's complete home-dashboard data."""

    current_student = get_current_student()
    student_name = current_student.name

    student = frappe.db.get_value(
        "Student",
        student_name,
        [
            "name", "full_name", "last_name", "class", "school",
            "email", "phone", "city", "parent_profile", "status",
            "creation",
        ],
        as_dict=True,
    )

    mi_fields = [
        "name", "assessment_status", "started_on", "completed_on",
        "total_score", "percentage", "top_mi_domain", "profile_band",
        "linguistic_percentage", "logical_mathematical_percentage",
        "spatial_percentage", "bodily_kinesthetic_percentage",
        "musical_percentage", "interpersonal_percentage",
        "intrapersonal_percentage", "naturalistic_percentage",
    ]
    mi = frappe.db.get_value(
        "MI Assessment",
        {"student": student_name},
        mi_fields,
        as_dict=True,
        order_by="creation desc",
    ) or frappe._dict({
        "name": None,
        "assessment_status": "Not Started",
        "started_on": None,
        "completed_on": None,
        "total_score": 0,
        "percentage": 0,
        "top_mi_domain": None,
        "profile_band": None,
    })

    riasec_fields = [
        "name", "assessment_status", "started_on", "completed_on",
        "holland_code", "top_riasec_domain", "second_riasec_domain",
        "third_riasec_domain", "profile_band", "realistic_percentage",
        "investigative_percentage", "artistic_percentage",
        "social_percentage", "enterprising_percentage",
        "conventional_percentage",
    ]
    riasec = frappe.db.get_value(
        "RIASEC Assessment",
        {"student": student_name},
        riasec_fields,
        as_dict=True,
        order_by="creation desc",
    ) or frappe._dict({
        "name": None,
        "assessment_status": "Not Started",
        "started_on": None,
        "completed_on": None,
        "holland_code": None,
        "top_riasec_domain": None,
        "second_riasec_domain": None,
        "third_riasec_domain": None,
        "profile_band": None,
    })

    mi_domains = [
        ("Linguistic", "linguistic_percentage"),
        ("Logical-Mathematical", "logical_mathematical_percentage"),
        ("Spatial", "spatial_percentage"),
        ("Bodily-Kinesthetic", "bodily_kinesthetic_percentage"),
        ("Musical", "musical_percentage"),
        ("Interpersonal", "interpersonal_percentage"),
        ("Intrapersonal", "intrapersonal_percentage"),
        ("Naturalistic", "naturalistic_percentage"),
    ]
    intelligences = sorted(
        [
            {
                "name": label,
                "percentage": float(mi.get(field) or 0),
                "score": round(float(mi.get(field) or 0) / 25, 2),
            }
            for label, field in mi_domains
        ],
        key=lambda item: item["percentage"],
        reverse=True,
    ) if mi.name else []
    top_intelligences = intelligences[:3]

    riasec_domains = [
        ("Realistic", "R", "realistic_percentage"),
        ("Investigative", "I", "investigative_percentage"),
        ("Artistic", "A", "artistic_percentage"),
        ("Social", "S", "social_percentage"),
        ("Enterprising", "E", "enterprising_percentage"),
        ("Conventional", "C", "conventional_percentage"),
    ]
    interests = sorted(
        [
            {
                "name": label,
                "code": code,
                "percentage": float(riasec.get(field) or 0),
                "score": round(float(riasec.get(field) or 0) / 25, 2),
            }
            for label, code, field in riasec_domains
        ],
        key=lambda item: item["percentage"],
        reverse=True,
    ) if riasec.name else []
    top_interests = interests[:3]

    mi_question_count = frappe.db.count(
        "MI Assessment Item",
        {"parent": mi.name, "parenttype": "MI Assessment"},
    ) if mi.name else 0
    riasec_question_count = frappe.db.count(
        "RIASEC Assessment Item",
        {"parent": riasec.name, "parenttype": "RIASEC Assessment"},
    ) if riasec.name else 0

    report = frappe.db.get_value(
        "Career Report",
        {"student": student_name},
        [
            "name", "report_status", "generated_on", "holland_code",
            "top_mi_domain", "second_mi_domain", "third_mi_domain",
            "profile_summary", "report_pdf", "report_version",
        ],
        as_dict=True,
        order_by="creation desc",
    )

    assignment = frappe.db.get_value(
        "Navigator Assignment",
        {"student": student_name, "assignment_status": ["!=", "Cancelled"]},
        [
            "name", "navigator_profile", "assignment_status", "assigned_on",
            "started_on", "completed_on",
        ],
        as_dict=True,
        order_by="creation desc",
    )
    navigator = None
    if assignment and assignment.navigator_profile:
        navigator = frappe.db.get_value(
            "Navigator Profile",
            assignment.navigator_profile,
            [
                "name", "navigator_name", "navigator_last_name", "email",
                "mobile_number", "qualification", "specialization", "city",
                "languages", "availability", "status", "active",
                "years_of_experience", "hours_per_month",
                "preferred_student_age_group", "verified_by", "verified_on",
            ],
            as_dict=True,
        )
        if navigator:
            navigator["assignment"] = assignment
            navigator["students_guided"] = frappe.db.count(
                "Navigator Assignment",
                {
                    "navigator_profile": assignment.navigator_profile,
                    "assignment_status": ["!=", "Cancelled"],
                },
            )

    sessions = frappe.get_all(
        "Navigation Session",
        filters={"student": student_name},
        fields=[
            "name", "navigator", "session_date", "start_time", "end_time",
            "session_mode", "status", "proposed_by", "discussion_notes",
            "student_questions", "action_items", "follow_up_required",
            "follow_up_date", "rescheduled_from",
        ],
        order_by="session_date asc",
    )

    mi_completed = mi.assessment_status == "Completed"
    riasec_completed = riasec.assessment_status == "Completed"
    profile_ready = bool(riasec.holland_code and mi_completed and riasec_completed)
    navigator_assigned = bool(navigator)
    completed_session = next(
        (session for session in sessions if session.status == "Completed"),
        None,
    )
    first_session = next(
        (session for session in sessions if session.status != "Cancelled"),
        sessions[0] if sessions else None,
    )

    progress_steps = [
        {"key": "registration", "label": "Registration confirmed", "complete": True},
        {
            "key": "mi", "label": "MI Assessment completed",
            "complete": mi_completed, "question_count": mi_question_count,
            "status": mi.assessment_status,
        },
        {
            "key": "riasec", "label": "RIASEC Assessment completed",
            "complete": riasec_completed, "question_count": riasec_question_count,
            "status": riasec.assessment_status,
        },
        {
            "key": "career_profile", "label": "Career profile generated",
            "complete": profile_ready,
        },
        {
            "key": "navigator", "label": "Navigator assigned",
            "complete": navigator_assigned,
        },
        {
            "key": "first_session", "label": "First counselling session",
            "complete": bool(completed_session),
            "status": first_session.status if first_session else "Not Scheduled",
        },
    ]
    completed_steps = sum(1 for step in progress_steps if step["complete"])

    holland_types = [item["name"] for item in top_interests]
    generated_description = None
    if profile_ready:
        generated_description = (
            f"Your {riasec.holland_code} profile combines "
            f"{' · '.join(holland_types)} interests"
        )
        if top_intelligences:
            generated_description += (
                f" with {top_intelligences[0]['name']} as your strongest intelligence."
            )
        else:
            generated_description += "."

    career_profile = {
        "ready": profile_ready,
        "report_name": report.name if report else None,
        "status": report.report_status if report else (
            "Assessment Profile Ready" if profile_ready else "Pending"
        ),
        "description": report.profile_summary if report and report.profile_summary
        else generated_description,
        "pdf_url": report.report_pdf if report else None,
        "generated_on": report.generated_on if report else riasec.completed_on,
        "version": report.report_version if report else None,
    }

    assessment_progress = {
        "mi": {
            "name": mi.name,
            "status": mi.assessment_status,
            "question_count": mi_question_count,
            "completed_on": mi.completed_on,
        },
        "riasec": {
            "name": riasec.name,
            "status": riasec.assessment_status,
            "question_count": riasec_question_count,
            "completed_on": riasec.completed_on,
        },
        "steps": progress_steps,
        "completed_steps": completed_steps,
        "total_steps": len(progress_steps),
        "percentage": round(completed_steps / len(progress_steps) * 100),
    }

    holland_code = {
        "code": riasec.holland_code,
        "types": holland_types,
        "label": " · ".join(holland_types),
    }

    return {
        "success": True,
        "account_type": "Student",
        "student": student,
        "assessment_progress": assessment_progress,
        "holland_code": holland_code,
        "intelligences": intelligences,
        "interests": interests,
        "top_intelligences": top_intelligences,
        "top_interests": top_interests,
        "career_profile": career_profile,
        "navigator": navigator,
        "sessions": sessions,
        "notifications": _get_portal_notifications(frappe.session.user),
        # Keep the original flat keys for existing callers such as the portal router.
        "student_name": student.full_name,
        "student_email": student.email,
        "student_class": student.get("class"),
        "student_city": student.city,
        "parent_profile": student.parent_profile,
        "mi_status": mi.assessment_status,
        "riasec_status": riasec.assessment_status,
        "report_status": career_profile["status"],
    }


# =============================================================
# NAVIGATOR PORTAL
# =============================================================

def get_current_navigator():
    """Return the Navigator Profile linked to the logged-in navigator."""

    user = get_current_user()
    if "JCNP Navigator" not in frappe.get_roles(user):
        frappe.throw("You are not authorized as a JCNP Navigator")

    fields = [
        "name", "navigator_name", "navigator_last_name", "email",
        "mobile_number", "city", "current_profession_designation",
        "industry_sector", "qualification", "specialization",
        "years_of_experience", "languages", "availability",
        "hours_per_month", "students_per_month", "preferred_student_age_group",
        "preferred_session_mode", "preferred_session_time", "status",
        "active", "safeguarding_declaration", "verified_on", "creation", "user",
    ]
    profile = frappe.db.get_value(
        "Navigator Profile", {"user": user}, fields, as_dict=True
    )

    if not profile:
        user_email = (frappe.db.get_value("User", user, "email") or user).strip().lower()
        profile = frappe.db.get_value(
            "Navigator Profile", {"email": user_email}, fields, as_dict=True
        )

    if not profile:
        frappe.throw("Navigator Profile not found for this user")

    return profile


def require_assigned_navigator_student(navigator_name, student):
    """Ensure a navigator can only create sessions for their own students."""

    assignment = frappe.db.exists(
        "Navigator Assignment",
        {
            "navigator_profile": navigator_name,
            "student": student,
            "assignment_status": ["!=", "Cancelled"],
        },
    )
    if not assignment:
        frappe.throw("This student is not assigned to your navigator profile")


def _validate_session_schedule(session_date, session_mode):
    """Validate values shared by student and navigator session proposals."""

    if session_mode not in ("Online", "Offline", "Phone", "Video Call"):
        frappe.throw("Please select a valid session mode")

    session_datetime = get_datetime(session_date)
    if not session_datetime:
        frappe.throw("Session date and time are required")
    if session_datetime <= now_datetime():
        frappe.throw("Please select a future session date and time")
    return session_datetime


def _validate_navigator_session_slot(navigator, session_datetime, exclude_session=None):
    """Prevent two active sessions from occupying the same Navigator slot."""

    filters = {
        "navigator": navigator,
        "session_date": session_datetime,
        "status": ["in", ["Proposed", "Confirmed", "Scheduled", "In Progress"]],
    }
    if exclude_session:
        filters["name"] = ["!=", exclude_session]
    conflict = frappe.db.exists("Navigation Session", filters)
    if conflict:
        frappe.throw("The Navigator already has an active session at this date and time")


def _clean_session_text(value, label, maximum):
    text = str(value or "").strip()
    if len(text) > maximum:
        frappe.throw(f"{label} cannot exceed {maximum} characters")
    return text


def _session_party_details(session):
    """Return the portal users and display names linked to a session."""

    student = frappe.db.get_value(
        "Student", session.student, ["full_name", "email", "user"], as_dict=True
    ) or frappe._dict()
    navigator = frappe.db.get_value(
        "Navigator Profile",
        session.navigator,
        ["navigator_name", "navigator_last_name", "email", "user"],
        as_dict=True,
    ) or frappe._dict()
    navigator["full_name"] = " ".join(
        filter(None, [navigator.navigator_name, navigator.navigator_last_name])
    ).strip() or "Navigator"
    student["full_name"] = student.full_name or "Student"
    return student, navigator


def _create_session_notification(user, session, subject, message):
    """Create an in-app notification without making session saves depend on it."""

    if not user or user == "Guest" or not frappe.db.exists("User", user):
        return
    try:
        roles = set(frappe.get_roles(user))
        if roles.intersection(JCNP_ADMIN_ROLES):
            link = "/desk/admin-dashboard#sessions"
        elif "JCNP Student" in roles:
            link = "/desk/student-dashboard#sessions"
        else:
            link = "/desk/navigator-dashboard#upcoming"
        frappe.get_doc({
            "doctype": "Notification Log",
            "for_user": user,
            "type": "Alert",
            "subject": subject,
            "email_content": message,
            "document_type": "Navigation Session",
            "document_name": session.name,
            "link": link,
        }).insert(ignore_permissions=True)
    except Exception:
        frappe.log_error(frappe.get_traceback(), "JCNP session notification failed")


def _send_session_email(recipient, subject, message):
    """Queue a plain transactional email without blocking the portal action."""

    if not recipient:
        return
    try:
        frappe.sendmail(
            recipients=[recipient],
            subject=subject,
            message=f"<p>{escape_html(message)}</p><p><a href='{frappe.utils.get_url()}/jcnp-login'>Open the JCNP portal</a></p>",
        )
    except Exception:
        frappe.log_error(frappe.get_traceback(), "JCNP session email failed")


def _notify_session_admins(session, subject, message):
    admin_users = frappe.get_all(
        "Has Role",
        filters={"role": ["in", list(JCNP_ADMIN_ROLES)]},
        pluck="parent",
    )
    for user in set(admin_users):
        if user != frappe.session.user and frappe.db.get_value("User", user, "enabled"):
            _create_session_notification(user, session, subject, message)


def _notify_session_event(session, event):
    """Notify the other party when a proposal is made or answered."""

    student, navigator = _session_party_details(session)
    when = get_datetime(session.session_date).strftime("%d %b %Y at %I:%M %p")
    mode = session.session_mode or "Online"

    if event == "proposed_by_student":
        subject = f"Session proposed by {student.full_name}"
        message = f"{student.full_name} proposed a {mode} session for {when}. Please accept or decline it in your JCNP portal."
        recipient_user, recipient_email = navigator.user, navigator.email
    elif event == "proposed_by_navigator":
        subject = f"Session proposed by {navigator.full_name}"
        message = f"{navigator.full_name} proposed a {mode} session for {when}. Please accept or decline it in your JCNP portal."
        recipient_user, recipient_email = student.user, student.email
    elif event == "student_response":
        subject = f"Session proposal {session.status.lower()}"
        message = f"{student.full_name} has {session.status.lower()} the {mode} session for {when}."
        recipient_user, recipient_email = navigator.user, navigator.email
    elif event == "navigator_log_updated":
        subject = "Counselling session log updated"
        message = f"{navigator.full_name} updated the completed {mode} session log for {when}."
        recipient_user, recipient_email = student.user, student.email
    elif event == "student_log_updated":
        subject = "Session log updated by student"
        message = f"{student.full_name} updated the completed {mode} session log for {when}."
        recipient_user, recipient_email = navigator.user, navigator.email
    elif event == "admin_log_updated":
        subject = "Counselling session log updated by JCNP Admin"
        message = f"The completed {mode} session log for {when} was updated by the programme administrator."
        for recipient_user, recipient_email in (
            (student.user, student.email),
            (navigator.user, navigator.email),
        ):
            _create_session_notification(recipient_user, session, subject, message)
            _send_session_email(recipient_email, f"JCNP: {subject}", message)
        return
    elif event == "admin_cancelled":
        subject = "Counselling session cancelled by JCNP Admin"
        message = f"The {mode} session for {when} has been cancelled by the programme administrator."
        for recipient_user, recipient_email in (
            (student.user, student.email),
            (navigator.user, navigator.email),
        ):
            _create_session_notification(recipient_user, session, subject, message)
            _send_session_email(recipient_email, f"JCNP: {subject}", message)
        return
    elif event == "rescheduled":
        subject = "Counselling session rescheduled"
        message = f"The {mode} counselling session has been rescheduled to {when}."
        for recipient_user, recipient_email in (
            (student.user, student.email),
            (navigator.user, navigator.email),
        ):
            _create_session_notification(recipient_user, session, subject, message)
            _send_session_email(recipient_email, f"JCNP: {subject}", message)
        _notify_session_admins(session, subject, message)
        return
    elif event == "navigator_status":
        subject = f"Counselling session {session.status.lower()}"
        message = f"{navigator.full_name} marked the {mode} session for {when} as {session.status.lower()}."
        recipient_user, recipient_email = student.user, student.email
    else:
        subject = f"Session proposal {session.status.lower()}"
        message = f"{navigator.full_name} has {session.status.lower()} the {mode} session for {when}."
        recipient_user, recipient_email = student.user, student.email

    _create_session_notification(recipient_user, session, subject, message)
    _send_session_email(recipient_email, f"JCNP: {subject}", message)
    _notify_session_admins(session, subject, message)


def _send_session_reminder(session, reminder_label):
    student, navigator = _session_party_details(session)
    when = get_datetime(session.session_date).strftime("%d %b %Y at %I:%M %p")
    mode = session.session_mode or "Online"
    subject = f"Counselling session reminder · {reminder_label}"
    message = f"Your {mode} counselling session is scheduled for {when}."
    for recipient_user, recipient_email in (
        (student.user, student.email),
        (navigator.user, navigator.email),
    ):
        _create_session_notification(recipient_user, session, subject, message)
        _send_session_email(recipient_email, f"JCNP: {subject}", message)
    _notify_session_admins(session, subject, message)


def send_counselling_session_reminders():
    """Hourly scheduler task for one-time 24-hour and 1-hour reminders."""

    current = now_datetime()
    sessions = frappe.get_all(
        "Navigation Session",
        filters={
            "status": ["in", ["Confirmed", "Scheduled"]],
            "session_date": ["between", [current, add_to_date(current, hours=25)]],
        },
        fields=[
            "name", "student", "navigator", "session_date", "session_mode",
            "reminder_24h_sent", "reminder_1h_sent",
        ],
    )
    for session in sessions:
        seconds_left = (get_datetime(session.session_date) - current).total_seconds()
        fieldname = None
        label = None
        if 0 < seconds_left <= 3600 and not cint(session.reminder_1h_sent):
            fieldname, label = "reminder_1h_sent", "in 1 hour"
        elif 3600 < seconds_left <= 86400 and not cint(session.reminder_24h_sent):
            fieldname, label = "reminder_24h_sent", "in 24 hours"
        if not fieldname:
            continue
        _send_session_reminder(session, label)
        frappe.db.set_value(
            "Navigation Session", session.name, fieldname, 1, update_modified=False
        )


def _reschedule_session(doc, session_date, session_mode, proposed_by):
    if doc.status not in ("Proposed", "Confirmed", "Scheduled", "In Progress"):
        frappe.throw("Only an active counselling session can be rescheduled")
    session_datetime = _validate_session_schedule(session_date, session_mode)
    if session_datetime == get_datetime(doc.session_date) and session_mode == doc.session_mode:
        frappe.throw("Please choose a different date, time, or mode")
    _validate_navigator_session_slot(doc.navigator, session_datetime, doc.name)

    replacement = frappe.get_doc({
        "doctype": "Navigation Session",
        "student": doc.student,
        "navigator": doc.navigator,
        "session_date": session_datetime,
        "session_mode": session_mode,
        "status": "Proposed",
        "proposed_by": proposed_by,
        "student_questions": doc.student_questions,
        "discussion_notes": doc.discussion_notes,
        "rescheduled_from": doc.name,
    })
    doc.status = "Cancelled"
    doc.save(ignore_permissions=True)
    replacement.insert(ignore_permissions=True)
    _notify_session_event(replacement, "rescheduled")
    return {"success": True, "session": replacement.name, "replaces": doc.name}


def _get_portal_notifications(user):
    return frappe.get_all(
        "Notification Log",
        filters={
            "for_user": user,
            "read": 0,
            "document_type": "Navigation Session",
        },
        fields=["name", "subject", "email_content", "link", "creation"],
        order_by="creation desc",
        limit_page_length=10,
    )


@frappe.whitelist()
def mark_portal_notifications_read(notifications=None):
    """Mark only the logged-in user's supplied portal notifications as read."""

    user = get_current_user()
    if isinstance(notifications, str):
        try:
            notifications = json.loads(notifications)
        except (TypeError, ValueError):
            notifications = [notifications]
    names = [str(name) for name in (notifications or []) if name]
    if names:
        frappe.db.set_value(
            "Notification Log",
            {"name": ["in", names], "for_user": user},
            "read",
            1,
            update_modified=False,
        )
    return {"success": True}


@frappe.whitelist()
def propose_student_session(session_date, session_mode="Online", student_questions=""):
    """Allow a student to propose a session to their assigned navigator."""

    student = get_current_student_id()
    assignment = frappe.db.get_value(
        "Navigator Assignment",
        {"student": student, "assignment_status": ["!=", "Cancelled"]},
        ["name", "navigator_profile"],
        as_dict=True,
        order_by="creation desc",
    )
    if not assignment or not assignment.navigator_profile:
        frappe.throw("A Navigator must be assigned before you can propose a session")

    existing = frappe.db.exists(
        "Navigation Session",
        {
            "student": student,
            "status": ["in", ["Proposed", "Confirmed", "Scheduled", "In Progress"]],
        },
    )
    if existing:
        frappe.throw("You already have an active session. Please respond to or complete it first")

    session_datetime = _validate_session_schedule(session_date, session_mode)
    _validate_navigator_session_slot(assignment.navigator_profile, session_datetime)
    session = frappe.get_doc({
        "doctype": "Navigation Session",
        "student": student,
        "navigator": assignment.navigator_profile,
        "session_date": session_datetime,
        "session_mode": session_mode,
        "status": "Proposed",
        "proposed_by": "Student",
        "student_questions": _clean_session_text(student_questions, "Student questions", 2000),
    })
    session.insert(ignore_permissions=True)
    _notify_session_event(session, "proposed_by_student")
    return {"success": True, "session": session.name, "status": session.status}


@frappe.whitelist()
def respond_student_session(session, action):
    """Allow a student to confirm/decline a Navigator proposal or cancel their own."""

    student = get_current_student_id()
    doc = frappe.get_doc("Navigation Session", session)
    if doc.student != student:
        frappe.throw("You are not authorized to update this session")
    if doc.status != "Proposed":
        frappe.throw("This session proposal has already been handled")

    action = str(action or "").strip().lower()
    if doc.proposed_by == "Navigator" and action in ("accept", "confirm"):
        doc.status = "Confirmed"
    elif action in ("decline", "reject", "cancel"):
        doc.status = "Cancelled"
    else:
        frappe.throw("Please select a valid session action")

    doc.save(ignore_permissions=True)
    _notify_session_event(doc, "student_response")
    return {"success": True, "session": doc.name, "status": doc.status}


@frappe.whitelist()
def reschedule_student_session(session, session_date, session_mode="Online"):
    """Replace the student's active session while retaining the old record."""

    student = get_current_student_id()
    if not session or not frappe.db.exists("Navigation Session", session):
        frappe.throw("Counselling session not found")
    doc = frappe.get_doc("Navigation Session", session)
    if doc.student != student:
        frappe.throw("You are not authorized to reschedule this session")
    return _reschedule_session(doc, session_date, session_mode, "Student")


@frappe.whitelist()
def update_navigator_profile(**values):
    """Update the editable public details of the logged-in navigator."""

    navigator = get_current_navigator()
    allowed_fields = {
        "navigator_name", "navigator_last_name", "mobile_number", "city",
        "current_profession_designation", "industry_sector", "qualification",
        "specialization", "languages", "preferred_student_age_group",
        "preferred_session_mode", "preferred_session_time",
    }
    doc = frappe.get_doc("Navigator Profile", navigator.name)
    for fieldname in allowed_fields:
        if fieldname in values:
            doc.set(fieldname, str(values.get(fieldname) or "").strip())

    if not doc.navigator_name or not doc.city:
        frappe.throw("First Name and City are required")

    doc.save(ignore_permissions=True)
    return {"success": True, "navigator": get_current_navigator()}


@frappe.whitelist()
def update_navigator_availability(hours_per_month=0, availability=""):
    """Save monthly capacity and availability for the logged-in navigator."""

    navigator = get_current_navigator()
    capacity = cint(hours_per_month)
    if capacity < 0 or capacity > 100:
        frappe.throw("Monthly capacity must be between 0 and 100")

    # These are independent portal preferences. Updating the two columns
    # atomically avoids Frappe's stale-document timestamp error when toggle
    # requests arrive close together or the profile is open in Desk.
    frappe.db.set_value(
        "Navigator Profile",
        navigator.name,
        {
            "hours_per_month": capacity,
            "availability": str(availability or "").strip(),
        },
    )
    return {"success": True, "navigator": get_current_navigator()}


@frappe.whitelist()
def save_navigator_session(
    student,
    session_date,
    session_mode="Online",
    status="Proposed",
    discussion_notes="",
    follow_up_required=0,
    follow_up_date=None,
):
    """Create a proposal or completed session from the Navigator portal."""

    if status == "Completed":
        return save_navigator_session_log(
            student=student,
            session_date=session_date,
            session_mode=session_mode,
            discussion_notes=discussion_notes,
        )

    navigator = get_current_navigator()
    require_assigned_navigator_student(navigator.name, student)

    if status not in ("Proposed", "Scheduled", "In Progress", "Completed"):
        frappe.throw("Please select a valid session status")

    existing = frappe.db.exists(
        "Navigation Session",
        {
            "student": student,
            "status": ["in", ["Proposed", "Confirmed", "Scheduled", "In Progress"]],
        },
    )
    if existing:
        frappe.throw("This student already has an active session")
    session_datetime = _validate_session_schedule(session_date, session_mode)
    _validate_navigator_session_slot(navigator.name, session_datetime)
    status = "Proposed"

    session = frappe.get_doc({
        "doctype": "Navigation Session",
        "student": student,
        "navigator": navigator.name,
        "session_date": session_datetime,
        "session_mode": session_mode,
        "status": status,
        "proposed_by": "Navigator",
        "discussion_notes": _clean_session_text(discussion_notes, "Discussion notes", 5000),
        "follow_up_required": cint(follow_up_required),
        "follow_up_date": follow_up_date or None,
    })
    session.insert(ignore_permissions=True)
    if session.status == "Proposed":
        _notify_session_event(session, "proposed_by_navigator")
    return {"success": True, "session": session.name}


def _validate_completed_session_log(
    navigator, student, session_date, session_mode, discussion_notes,
    exclude_session=None,
):
    session_datetime = get_datetime(session_date)
    if not session_datetime:
        frappe.throw("Session date and time are required")
    if session_datetime > add_to_date(now_datetime(), minutes=5):
        frappe.throw("A completed session log cannot have a future date and time")
    if session_mode not in ("Online", "Offline", "Phone", "Video Call"):
        frappe.throw("Please select a valid session mode")
    notes = _clean_session_text(discussion_notes, "Discussion notes", 5000)
    if not notes:
        frappe.throw("Discussion notes are required for a completed session log")

    filters = {
        "navigator": navigator,
        "student": student,
        "session_date": session_datetime,
        "status": "Completed",
    }
    if exclude_session:
        filters["name"] = ["!=", exclude_session]
    if frappe.db.exists("Navigation Session", filters):
        frappe.throw("A completed session log already exists for this student and time")
    return session_datetime, notes


@frappe.whitelist()
def save_navigator_session_log(
    student=None,
    session_date=None,
    session_mode="Online",
    discussion_notes="",
    action_items="",
    navigator_remarks="",
    session=None,
):
    """Add or update a completed log using the existing Navigation Session record."""

    navigator = get_current_navigator()
    existing = None
    if session:
        if not frappe.db.exists("Navigation Session", session):
            frappe.throw("Counselling session not found")
        existing = frappe.get_doc("Navigation Session", session)
        if existing.navigator != navigator.name:
            frappe.throw("You are not authorized to update this session log")
        if existing.status not in ("Confirmed", "Scheduled", "In Progress", "Completed"):
            frappe.throw("Only a confirmed, in-progress, or completed session can be logged")
        student = existing.student

    if not student:
        frappe.throw("Please select a student")
    if not existing:
        require_assigned_navigator_student(navigator.name, student)
    session_datetime, notes = _validate_completed_session_log(
        navigator.name,
        student,
        session_date,
        session_mode,
        discussion_notes,
        existing.name if existing else None,
    )
    values = {
        "session_date": session_datetime,
        "session_mode": session_mode,
        "discussion_notes": notes,
        "action_items": _clean_session_text(action_items, "Action items", 3000),
        "navigator_remarks": _clean_session_text(
            navigator_remarks, "Navigator remarks", 1000
        ),
        "status": "Completed",
    }
    if existing:
        existing.update(values)
        existing.save(ignore_permissions=True)
        session_doc = existing
    else:
        session_doc = frappe.get_doc({
            "doctype": "Navigation Session",
            "student": student,
            "navigator": navigator.name,
            "proposed_by": "Navigator",
            **values,
        })
        session_doc.insert(ignore_permissions=True)

    _notify_session_event(session_doc, "navigator_log_updated")

    return {
        "success": True,
        "session": session_doc.name,
        "status": session_doc.status,
        "updated": bool(existing),
    }


@frappe.whitelist()
def save_student_session_log(
    session,
    session_date,
    session_mode="Online",
    discussion_notes="",
    action_items="",
    student_questions="",
):
    """Allow a student to update the shared fields of their completed log."""

    student = get_current_student_id()
    if not session or not frappe.db.exists("Navigation Session", session):
        frappe.throw("Counselling session not found")
    doc = frappe.get_doc("Navigation Session", session)
    if doc.student != student:
        frappe.throw("You are not authorized to update this session log")
    if doc.status != "Completed":
        frappe.throw("Only a completed session log can be edited")
    session_datetime, notes = _validate_completed_session_log(
        doc.navigator,
        student,
        session_date,
        session_mode,
        discussion_notes,
        doc.name,
    )
    doc.update({
        "session_date": session_datetime,
        "session_mode": session_mode,
        "discussion_notes": notes,
        "action_items": _clean_session_text(action_items, "Action items", 3000),
        "student_questions": _clean_session_text(
            student_questions, "Student questions", 2000
        ),
    })
    doc.save(ignore_permissions=True)
    _notify_session_event(doc, "student_log_updated")
    return {"success": True, "session": doc.name, "status": doc.status}


@frappe.whitelist()
def save_admin_session_log(
    session,
    session_date,
    session_mode="Online",
    discussion_notes="",
    action_items="",
    navigator_remarks="",
):
    """Allow a programme admin to update any completed session log."""

    require_jcnp_admin()
    if not session or not frappe.db.exists("Navigation Session", session):
        frappe.throw("Counselling session not found")
    doc = frappe.get_doc("Navigation Session", session)
    if doc.status != "Completed":
        frappe.throw("Only a completed session log can be edited")
    session_datetime, notes = _validate_completed_session_log(
        doc.navigator,
        doc.student,
        session_date,
        session_mode,
        discussion_notes,
        doc.name,
    )
    doc.update({
        "session_date": session_datetime,
        "session_mode": session_mode,
        "discussion_notes": notes,
        "action_items": _clean_session_text(action_items, "Action items", 3000),
        "navigator_remarks": _clean_session_text(
            navigator_remarks, "Navigator remarks", 1000
        ),
    })
    doc.save(ignore_permissions=True)
    _notify_session_event(doc, "admin_log_updated")
    return {"success": True, "session": doc.name, "status": doc.status}


@frappe.whitelist()
def respond_navigator_session(session, action):
    """Allow the assigned navigator to confirm or decline a student proposal."""

    navigator = get_current_navigator()
    doc = frappe.get_doc("Navigation Session", session)
    require_assigned_navigator_student(navigator.name, doc.student)
    if doc.navigator != navigator.name:
        frappe.throw("You are not authorized to update this session")
    if doc.status != "Proposed":
        frappe.throw("This student proposal has already been handled")

    action = str(action or "").strip().lower()
    if doc.proposed_by == "Student" and action in ("accept", "confirm"):
        doc.status = "Confirmed"
    elif action in ("decline", "reject", "cancel"):
        doc.status = "Cancelled"
    else:
        frappe.throw("Please select a valid session action")

    doc.save(ignore_permissions=True)
    _notify_session_event(doc, "navigator_response")
    return {"success": True, "session": doc.name, "status": doc.status}


@frappe.whitelist()
def update_navigator_session_status(session, action):
    """Move an assigned Navigator's confirmed session through valid final states."""

    navigator = get_current_navigator()
    if not session or not frappe.db.exists("Navigation Session", session):
        frappe.throw("Counselling session not found")

    doc = frappe.get_doc("Navigation Session", session)
    if doc.navigator != navigator.name:
        frappe.throw("You are not authorized to update this session")
    require_assigned_navigator_student(navigator.name, doc.student)

    action = str(action or "").strip().lower()
    transitions = {
        "start": ({"Confirmed", "Scheduled"}, "In Progress"),
        "complete": ({"Confirmed", "Scheduled", "In Progress"}, "Completed"),
        "cancel": ({"Confirmed", "Scheduled", "In Progress"}, "Cancelled"),
    }
    if action not in transitions:
        frappe.throw("Please select a valid session action")
    allowed_statuses, next_status = transitions[action]
    if doc.status not in allowed_statuses:
        frappe.throw(f"A {doc.status} session cannot be marked as {next_status}")

    doc.status = next_status
    doc.save(ignore_permissions=True)
    _notify_session_event(doc, "navigator_status")
    return {"success": True, "session": doc.name, "status": doc.status}


@frappe.whitelist()
def reschedule_navigator_session(session, session_date, session_mode="Online"):
    """Replace an assigned Navigator's active session and keep its history."""

    navigator = get_current_navigator()
    if not session or not frappe.db.exists("Navigation Session", session):
        frappe.throw("Counselling session not found")
    doc = frappe.get_doc("Navigation Session", session)
    if doc.navigator != navigator.name:
        frappe.throw("You are not authorized to reschedule this session")
    require_assigned_navigator_student(navigator.name, doc.student)
    return _reschedule_session(doc, session_date, session_mode, "Navigator")


@frappe.whitelist()
def get_navigator_dashboard():
    """Return data belonging to the logged-in navigator only."""

    navigator = get_current_navigator()
    assignments = frappe.get_all(
        "Navigator Assignment",
        filters={
            "navigator_profile": navigator.name,
            "assignment_status": ["!=", "Cancelled"],
        },
        fields=[
            "name", "student", "assignment_status", "assigned_on",
            "started_on", "completed_on",
        ],
        order_by="assigned_on desc, creation desc",
    )

    student_rows = []
    seen_students = set()
    for assignment in assignments:
        if not assignment.student or assignment.student in seen_students:
            continue
        seen_students.add(assignment.student)

        student = frappe.db.get_value(
            "Student", assignment.student,
            ["name", "full_name", "class", "school", "city", "status"],
            as_dict=True,
        )
        if not student:
            continue

        report = frappe.db.get_value(
            "Career Report", {"student": student.name},
            [
                "name", "report_status", "generated_on", "holland_code",
                "top_mi_domain", "profile_summary", "report_pdf", "report_version",
            ],
            as_dict=True, order_by="creation desc",
        )
        mi = frappe.db.get_value(
            "MI Assessment", {"student": student.name},
            ["name", "assessment_status", "completed_on", "top_mi_domain"],
            as_dict=True, order_by="creation desc",
        ) or frappe._dict({"assessment_status": "Not Started"})
        riasec = frappe.db.get_value(
            "RIASEC Assessment", {"student": student.name},
            ["name", "assessment_status", "completed_on", "holland_code"],
            as_dict=True, order_by="creation desc",
        ) or frappe._dict({"assessment_status": "Not Started"})
        sessions = frappe.get_all(
            "Navigation Session",
            filters={"student": student.name, "navigator": navigator.name},
            fields=[
                "name", "session_date", "start_time", "end_time",
                "session_mode", "status", "proposed_by", "discussion_notes",
                "action_items", "navigator_remarks", "follow_up_required",
                "follow_up_date", "rescheduled_from",
            ],
            order_by="session_date desc",
        )
        student_rows.append({
            "student": student,
            "assignment": assignment,
            "report": report,
            "mi": mi,
            "riasec": riasec,
            "sessions": sessions,
            "session_count": sum(1 for session in sessions if session.status != "Cancelled"),
        })

    all_sessions = frappe.get_all(
        "Navigation Session",
        filters={"navigator": navigator.name},
        fields=[
            "name", "student", "session_date", "start_time", "end_time",
            "session_mode", "status", "proposed_by", "discussion_notes",
            "action_items", "navigator_remarks", "follow_up_required",
            "follow_up_date", "rescheduled_from",
        ],
        order_by="session_date desc",
    )
    student_labels = {
        row["student"].name: row["student"].full_name for row in student_rows
    }
    for session in all_sessions:
        session["student_name"] = student_labels.get(session.student, session.student)

    upcoming_sessions = [
        session for session in all_sessions
        if session.status in ("Proposed", "Confirmed", "Scheduled", "In Progress")
    ]
    completed_sessions = [
        session for session in all_sessions if session.status == "Completed"
    ]
    attention_items = [
        {
            "student": row["student"].name,
            "student_name": row["student"].full_name,
            "assigned_on": row["assignment"].assigned_on,
            "message": "Report ready, no session booked yet",
        }
        for row in student_rows
        if row["report"]
        and row["report"].report_status == "Generated"
        and not row["sessions"]
    ]

    return {
        "success": True,
        "navigator": navigator,
        "students": student_rows,
        "sessions": all_sessions,
        "upcoming_sessions": upcoming_sessions,
        "attention_items": attention_items,
        "notifications": _get_portal_notifications(frappe.session.user),
        "counts": {
            "students": len(student_rows),
            "sessions_logged": len(completed_sessions),
            "upcoming": len(upcoming_sessions),
        },
    }


def require_jcnp_admin():
    """Allow programme admins and managers to use the admin portal APIs."""

    user = get_current_user()
    roles = set(frappe.get_roles(user))
    if not roles.intersection({"JCNP Admin", "JCNP Manager", "System Manager"}):
        frappe.throw("You are not authorized as a JCNP Admin")
    return user


@frappe.whitelist()
def get_admin_dashboard():
    """Return the programme-wide data used by the JCNP admin portal."""

    require_jcnp_admin()
    students = frappe.get_all(
        "Student",
        fields=["name", "full_name", "class", "school", "city", "status", "parent_profile", "creation"],
        order_by="creation desc",
    )
    parent_names = {student.parent_profile for student in students if student.parent_profile}
    parents = frappe.get_all(
        "Parent Profile",
        filters={"name": ["in", list(parent_names)]} if parent_names else {"name": ["in", [""]]},
        fields=["name", "first_name", "last_name", "email", "mobile_no", "city", "creation"],
        order_by="creation desc",
    )
    parent_map = {parent.name: parent for parent in parents}

    navigators = frappe.get_all(
        "Navigator Profile",
        fields=[
            "name", "navigator_name", "navigator_last_name", "email", "city",
            "status", "active", "hours_per_month", "verified_on", "creation",
        ],
        order_by="creation desc",
    )
    navigator_map = {navigator.name: navigator for navigator in navigators}
    navigator_load = {navigator.name: 0 for navigator in navigators}

    assignments = frappe.get_all(
        "Navigator Assignment",
        filters={"assignment_status": ["!=", "Cancelled"]},
        fields=["name", "student", "navigator_profile", "assignment_status", "assigned_on"],
        order_by="assigned_on desc, creation desc",
    )
    assignment_by_student = {}
    for assignment in assignments:
        if assignment.student not in assignment_by_student:
            assignment_by_student[assignment.student] = assignment
        if assignment.navigator_profile in navigator_load:
            navigator_load[assignment.navigator_profile] += 1

    sessions = frappe.get_all(
        "Navigation Session",
        fields=[
            "name", "student", "navigator", "session_date", "start_time", "end_time",
            "session_mode", "status", "follow_up_required", "follow_up_date",
            "discussion_notes", "action_items", "navigator_remarks",
            "student_questions", "rescheduled_from",
        ],
        order_by="session_date desc",
    )
    student_map = {student.name: student for student in students}
    for session in sessions:
        student = student_map.get(session.student)
        navigator = navigator_map.get(session.navigator)
        session["student_name"] = student.full_name if student else session.student
        session["navigator_name"] = (
            " ".join(filter(None, [navigator.navigator_name, navigator.navigator_last_name]))
            if navigator else session.navigator
        )

    student_rows = []
    for student in students:
        mi = frappe.db.get_value(
            "MI Assessment", {"student": student.name},
            ["name", "assessment_status", "completed_on", "top_mi_domain"],
            as_dict=True, order_by="creation desc",
        ) or frappe._dict({"assessment_status": "Not Started"})
        riasec = frappe.db.get_value(
            "RIASEC Assessment", {"student": student.name},
            ["name", "assessment_status", "completed_on", "holland_code"],
            as_dict=True, order_by="creation desc",
        ) or frappe._dict({"assessment_status": "Not Started"})
        report = frappe.db.get_value(
            "Career Report", {"student": student.name},
            ["name", "report_status", "holland_code", "report_pdf", "generated_on"],
            as_dict=True, order_by="creation desc",
        )
        assignment = assignment_by_student.get(student.name)
        navigator = navigator_map.get(assignment.navigator_profile) if assignment else None
        student_rows.append({
            "student": student,
            "parent": parent_map.get(student.parent_profile),
            "mi": mi,
            "riasec": riasec,
            "report": report,
            "assignment": assignment,
            "navigator": navigator,
            "session_count": sum(
                1 for session in sessions
                if session.student == student.name and session.status != "Cancelled"
            ),
        })

    consents = frappe.get_all(
        "Guardian Consent",
        fields=[
            "name", "student", "parent_profile", "consent_status", "consent_date",
            "consented_on", "consent_version", "creation",
        ],
        order_by="creation desc",
    )
    for consent in consents:
        student = student_map.get(consent.student)
        parent = parent_map.get(consent.parent_profile)
        consent["student_name"] = student.full_name if student else consent.student
        consent["parent_name"] = (
            " ".join(filter(None, [parent.first_name, parent.last_name]))
            if parent else consent.parent_profile
        )

    email_logs = frappe.get_all(
        "JCNP Email Log",
        fields=["name", "recipient_email", "email_type", "status", "sent_on", "creation"],
        order_by="creation desc", limit_page_length=20,
    )
    settings = frappe.db.get_value(
        "JCNP Settings", "JCNP Settings",
        [
            "programme_name", "programme_email", "site_url", "admin_email",
            "consent_version", "whatsapp_enabled", "parent_mobile_otp_enabled",
            "student_login_enabled",
        ],
        as_dict=True,
    ) or frappe._dict()

    for navigator in navigators:
        navigator["assigned_students"] = navigator_load.get(navigator.name, 0)

    both_complete = sum(
        1 for row in student_rows
        if row["mi"].assessment_status == "Completed"
        and row["riasec"].assessment_status == "Completed"
    )
    awaiting_assignment = sum(
        1 for row in student_rows
        if row["mi"].assessment_status == "Completed"
        and row["riasec"].assessment_status == "Completed"
        and not row["assignment"]
    )

    return {
        "success": True,
        "students": student_rows,
        "parents": parents,
        "navigators": navigators,
        "sessions": sessions,
        "consents": consents,
        "email_logs": email_logs,
        "notifications": _get_portal_notifications(frappe.session.user),
        "settings": settings,
        "counts": {
            "students": len(student_rows),
            "both_tests_done": both_complete,
            "sessions": sum(1 for session in sessions if session.status == "Completed"),
            "awaiting_assignment": awaiting_assignment,
            "tests_pending": len(student_rows) - both_complete,
            "navigator_applications": sum(1 for nav in navigators if nav.status in ("Applied", "Under Review")),
        },
    }


@frappe.whitelist()
def approve_navigator(navigator_profile):
    """Approve a pending Navigator application and issue portal credentials."""

    require_jcnp_admin()
    if not frappe.db.exists("Navigator Profile", navigator_profile):
        frappe.throw("Navigator application not found")

    navigator = frappe.get_doc("Navigator Profile", navigator_profile)
    if navigator.status == "Active" and navigator.active:
        return {"success": True, "navigator_profile": navigator.name}
    if navigator.status not in ("Applied", "Under Review"):
        frappe.throw("Only a pending Navigator application can be approved")

    navigator.status = "Active"
    navigator.save(ignore_permissions=True)
    frappe.db.commit()
    return {"success": True, "navigator_profile": navigator.name}


@frappe.whitelist()
def assign_navigator(student, navigator_profile):
    """Assign an active navigator and make it visible in all stakeholder portals."""

    user = require_jcnp_admin()
    if not frappe.db.exists("Student", student):
        frappe.throw("Student not found")

    navigator = frappe.db.get_value(
        "Navigator Profile", navigator_profile,
        ["name", "status", "active"], as_dict=True,
    )
    if not navigator or (navigator.status != "Active" and not navigator.active):
        frappe.throw("Please choose an active Navigator")

    existing = frappe.db.get_value(
        "Navigator Assignment",
        {"student": student, "assignment_status": ["!=", "Cancelled"]},
        "name",
    )
    if existing:
        frappe.throw("This student already has an active Navigator assignment")

    assignment = frappe.get_doc({
        "doctype": "Navigator Assignment",
        "student": student,
        "navigator_profile": navigator_profile,
        "assignment_status": "Assigned",
        "assigned_on": now_datetime(),
        "assigned_by": user,
    })
    assignment.insert(ignore_permissions=True)
    frappe.db.commit()
    return {"success": True, "assignment": assignment.name}


@frappe.whitelist()
def cancel_navigator_assignment(assignment):
    """Cancel an active assignment while preserving its audit history."""

    require_jcnp_admin()
    if not assignment or not frappe.db.exists("Navigator Assignment", assignment):
        frappe.throw("Navigator assignment not found")

    assignment_doc = frappe.get_doc("Navigator Assignment", assignment)
    if assignment_doc.assignment_status == "Cancelled":
        return {"success": True, "assignment": assignment_doc.name}

    assignment_doc.assignment_status = "Cancelled"
    assignment_doc.save(ignore_permissions=True)
    frappe.db.commit()

    return {"success": True, "assignment": assignment_doc.name}


@frappe.whitelist()
def cancel_admin_session(session):
    """Allow a programme admin to cancel an active counselling session."""

    require_jcnp_admin()
    if not session or not frappe.db.exists("Navigation Session", session):
        frappe.throw("Counselling session not found")

    session_doc = frappe.get_doc("Navigation Session", session)
    if session_doc.status == "Cancelled":
        return {
            "success": True,
            "session": session_doc.name,
            "status": session_doc.status,
        }
    if session_doc.status not in ("Proposed", "Confirmed", "Scheduled", "In Progress"):
        frappe.throw("Only an active counselling session can be cancelled")

    session_doc.status = "Cancelled"
    session_doc.save(ignore_permissions=True)
    _notify_session_event(session_doc, "admin_cancelled")
    frappe.db.commit()

    return {
        "success": True,
        "session": session_doc.name,
        "status": session_doc.status,
    }


@frappe.whitelist()
def reschedule_admin_session(session, session_date, session_mode="Online"):
    """Allow an admin to replace an active session without deleting history."""

    require_jcnp_admin()
    if not session or not frappe.db.exists("Navigation Session", session):
        frappe.throw("Counselling session not found")
    session_doc = frappe.get_doc("Navigation Session", session)
    return _reschedule_session(
        session_doc, session_date, session_mode, "Navigator"
    )


# =============================================================
# PORTAL DASHBOARD ROUTER
# =============================================================

@frappe.whitelist()
def get_portal_dashboard():

    user = get_current_user()

    roles = frappe.get_roles(user)

    if "JCNP Parent" in roles:

        data = get_parent_dashboard()

        data["redirect"] = (
            "/desk/parent-dashboard"
        )

        data["user"] = user

        return data

    if "JCNP Student" in roles:

        data = get_student_dashboard()

        data["redirect"] = (
            "/desk/student-dashboard"
        )

        data["user"] = user

        return data

    if "JCNP Navigator" in roles:

        data = get_navigator_dashboard()

        data["redirect"] = (
            "/desk/navigator-dashboard"
        )

        data["user"] = user

        return data

    if "JCNP Admin" in roles or "JCNP Manager" in roles:

        data = get_admin_dashboard()

        data["redirect"] = (
            "/desk/admin-dashboard"
        )

        data["user"] = user

        return data

    frappe.throw(
        "This account is not configured as a "
        "JCNP Student, Parent, Navigator, or Admin."
    )


# =============================================================
# GET STUDENT ASSIGNMENTS
# =============================================================

@frappe.whitelist()
def get_student_assignments():

    student = get_current_student_id()

    if not frappe.db.exists(
        "DocType",
        "JCNP Assignment"
    ):
        return {
            "success": True,
            "student": student,
            "assignments": [],
            "count": 0,
        }

    assignments = frappe.get_all(
        "JCNP Assignment",
        filters={
            "assigned_to": student,
            "status": "Published",
        },
        fields=[
            "name",
            "assignment_title",
            "description",
            "due_date",
            "status",
        ],
        order_by="due_date asc"
    )

    for assignment in assignments:

        submission = frappe.db.get_value(
            "JCNP Assignment Submission",
            {
                "assignment":
                    assignment.name,

                "student":
                    student,
            },
            [
                "name",
                "status",
                "submitted_on",
            ],
            as_dict=True
        )

        if submission:

            assignment["submission"] = (
                submission.name
            )

            assignment["submission_status"] = (
                submission.status
            )

            assignment["submitted_on"] = (
                submission.submitted_on
            )

        else:

            assignment["submission"] = None

            assignment["submission_status"] = (
                "Not Submitted"
            )

            assignment["submitted_on"] = None

    return {

        "success": True,

        "student": student,

        "assignments": assignments,

        "count": len(assignments),
    }


# =============================================================
# GET ASSIGNMENT
# =============================================================

@frappe.whitelist()
def get_assignment(assignment):

    if not assignment:
        frappe.throw(
            "Assignment is required"
        )

    student = get_current_student_id()

    assignment_doc = frappe.get_doc(
        "JCNP Assignment",
        assignment
    )

    if assignment_doc.assigned_to != student:
        frappe.throw(
            "You are not authorized to access this assignment"
        )

    if assignment_doc.status != "Published":
        frappe.throw(
            "This assignment is not available"
        )

    questions = []

    for row in assignment_doc.questions:

        question_data = {

            "name":
                row.name,

            "question":
                row.question,

            "question_type":
                row.question_type,

            "options":
                row.options,

            "question_no":
                row.idx,
        }

        if row.options:

            question_data["options_list"] = [
                option.strip()
                for option in str(
                    row.options
                ).split("\n")
                if option.strip()
            ]

        else:

            question_data["options_list"] = []

        questions.append(
            question_data
        )

    submission = frappe.db.get_value(
        "JCNP Assignment Submission",
        {
            "assignment": assignment,
            "student": student,
        },
        [
            "name",
            "answers",
            "submitted_on",
            "status",
        ],
        as_dict=True
    )

    return {

        "success": True,

        "assignment": {

            "name":
                assignment_doc.name,

            "assignment_title":
                assignment_doc.assignment_title,

            "description":
                assignment_doc.description,

            "due_date":
                assignment_doc.due_date,

            "status":
                assignment_doc.status,
        },

        "questions": questions,

        "submission": submission,
    }


# =============================================================
# SUBMIT ASSIGNMENT
# =============================================================

@frappe.whitelist()
def submit_assignment(
    assignment,
    answers
):

    if not assignment:
        frappe.throw(
            "Assignment is required"
        )

    if not answers:
        frappe.throw(
            "Answers are required"
        )

    student = get_current_student_id()

    assignment_doc = frappe.get_doc(
        "JCNP Assignment",
        assignment
    )

    if assignment_doc.assigned_to != student:
        frappe.throw(
            "You are not authorized to submit this assignment"
        )

    if assignment_doc.status != "Published":
        frappe.throw(
            "This assignment is not available"
        )

    if isinstance(answers, (dict, list)):
        answers = json.dumps(answers)

    existing_submission = frappe.db.get_value(
        "JCNP Assignment Submission",
        {
            "assignment": assignment,
            "student": student,
        },
        "name"
    )

    if existing_submission:

        submission = frappe.get_doc(
            "JCNP Assignment Submission",
            existing_submission
        )

        submission.answers = answers

        submission.submitted_on = (
            now_datetime()
        )

        submission.status = "Submitted"

        submission.save(
            ignore_permissions=True
        )

    else:

        submission = frappe.get_doc({

            "doctype":
                "JCNP Assignment Submission",

            "assignment":
                assignment,

            "student":
                student,

            "answers":
                answers,

            "submitted_on":
                now_datetime(),

            "status":
                "Submitted",
        })

        submission.insert(
            ignore_permissions=True
        )

    frappe.db.commit()

    return {

        "success": True,

        "message":
            "Assignment submitted successfully",

        "submission":
            submission.name,

        "assignment":
            assignment,

        "student":
            student,

        "status":
            "Submitted",

        "submitted_on":
            submission.submitted_on,
    }


# =============================================================
# MI ASSESSMENT - GET
# =============================================================

def _require_assessment_result_access(student):
    """Allow a student, their assigned Navigator, or a programme admin to view results."""

    scope = _portal_scope()
    if scope.is_admin or scope.student == student:
        return
    if scope.navigator and frappe.db.exists(
        "Navigator Assignment",
        {
            "student": student,
            "navigator_profile": scope.navigator,
            "assignment_status": ["!=", "Cancelled"],
        },
    ):
        return
    frappe.throw("You are not authorized to view this assessment result")


@frappe.whitelist()
def get_assessment_result(student, assessment_type):
    """Return one normalized, read-only MI or RIASEC result for portal dialogs."""

    if not student or not frappe.db.exists("Student", student):
        frappe.throw("Student not found")
    assessment_type = str(assessment_type or "").strip().lower()
    if assessment_type not in ("mi", "riasec"):
        frappe.throw("Assessment type must be MI or RIASEC")
    _require_assessment_result_access(student)

    is_mi = assessment_type == "mi"
    doctype = "MI Assessment" if is_mi else "RIASEC Assessment"
    assessment_name = frappe.db.get_value(
        doctype, {"student": student}, "name", order_by="creation desc"
    )
    if not assessment_name:
        frappe.throw(f"{doctype} not found for this student")

    assessment = frappe.get_doc(doctype, assessment_name)
    if assessment.assessment_status != "Completed":
        frappe.throw(f"{doctype} is not completed yet")

    if is_mi:
        domain_fields = [
            ("Linguistic", "linguistic_average", "linguistic_percentage"),
            ("Logical-Mathematical", "logical_mathematical_average", "logical_mathematical_percentage"),
            ("Spatial", "spatial_average", "spatial_percentage"),
            ("Bodily-Kinesthetic", "bodily_kinesthetic_average", "bodily_kinesthetic_percentage"),
            ("Musical", "musical_average", "musical_percentage"),
            ("Interpersonal", "interpersonal_average", "interpersonal_percentage"),
            ("Intrapersonal", "intrapersonal_average", "intrapersonal_percentage"),
            ("Naturalistic", "naturalistic_average", "naturalistic_percentage"),
        ]
        item_question_field = "mi_assessment_item"
        summary = assessment.top_mi_domain
    else:
        domain_fields = [
            ("Realistic", "realistic_average", "realistic_percentage"),
            ("Investigative", "investigative_average", "investigative_percentage"),
            ("Artistic", "artistic_average", "artistic_percentage"),
            ("Social", "social_average", "social_percentage"),
            ("Enterprising", "enterprising_average", "enterprising_percentage"),
            ("Conventional", "conventional_average", "conventional_percentage"),
        ]
        item_question_field = "question"
        summary = assessment.holland_code

    domains = sorted(
        [
            {
                "name": label,
                "average": float(assessment.get(average_field) or 0),
                "percentage": float(assessment.get(percentage_field) or 0),
            }
            for label, average_field, percentage_field in domain_fields
        ],
        key=lambda item: item["percentage"],
        reverse=True,
    )
    responses = [
        {
            "question_no": row.idx,
            "question": row.get(item_question_field),
            "domain": row.domain,
            "score": int(row.score) if row.score else None,
        }
        for row in assessment.assessment_items
    ]
    return {
        "success": True,
        "type": assessment_type,
        "assessment": assessment.name,
        "student": student,
        "student_name": frappe.db.get_value("Student", student, "full_name") or student,
        "status": assessment.assessment_status,
        "completed_on": assessment.completed_on,
        "profile_band": assessment.profile_band,
        "summary": summary,
        "domains": domains,
        "responses": responses,
    }

@frappe.whitelist()
def get_mi_assessment():

    student = get_current_student_id()

    assessment_name = frappe.db.get_value(
        "MI Assessment",
        {
            "student": student
        },
        "name",
        order_by="creation desc"
    )

    if not assessment_name:
        frappe.throw(
            "MI Assessment not found for this student"
        )

    assessment = frappe.get_doc(
        "MI Assessment",
        assessment_name
    )

    questions = []

    for row in assessment.assessment_items:

        questions.append({

            "name": row.name,

            "question_no": row.idx,

            "question":
                row.mi_assessment_item,

            "domain":
                row.domain,

            "score":
                int(row.score)
                if row.score
                else None,
        })

    return {

        "success": True,

        "assessment":
            assessment.name,

        "student":
            student,

        "status":
            assessment.assessment_status,

        "started_on":
            assessment.started_on,

        "completed_on":
            assessment.completed_on,

        "total_score":
            assessment.total_score,

        "percentage":
            assessment.percentage,

        "top_mi_domain":
            assessment.top_mi_domain,

        "profile_band":
            assessment.profile_band,

        "questions":
            questions,

        "count":
            len(questions),
    }


# =============================================================
# MI ASSESSMENT - START
# =============================================================

@frappe.whitelist()
def start_mi_assessment():

    student = get_current_student_id()

    assessment_name = frappe.db.get_value(
        "MI Assessment",
        {
            "student": student
        },
        "name",
        order_by="creation desc"
    )

    if not assessment_name:

        assessment = frappe.get_doc({

            "doctype":
                "MI Assessment",

            "student":
                student,

            "assessment_status":
                "Not Started",
        })

        populate_assessment_questions(assessment)

        assessment.insert(
            ignore_permissions=True
        )

    else:

        assessment = frappe.get_doc(
            "MI Assessment",
            assessment_name
        )

        if not assessment.assessment_items:
            populate_assessment_questions(assessment)
            assessment.save(ignore_permissions=True)

    if assessment.assessment_status == "Completed":

        return {

            "success": True,

            "message":
                "MI Assessment already completed",

            "assessment":
                assessment.name,

            "student":
                student,

            "status":
                "Completed",

            "completed_on":
                assessment.completed_on,

            "question_count":
                len(
                    assessment.assessment_items
                ),
        }

    if assessment.assessment_status == "Not Started":

        assessment.assessment_status = (
            "In Progress"
        )

        assessment.started_on = (
            now_datetime()
        )

        assessment.save(
            ignore_permissions=True
        )

        frappe.db.commit()

    return {

        "success": True,

        "message":
            "MI Assessment started successfully",

        "assessment":
            assessment.name,

        "student":
            student,

        "status":
            assessment.assessment_status,

        "started_on":
            assessment.started_on,

        "question_count":
            len(
                assessment.assessment_items
            ),
    }


# =============================================================
# MI ASSESSMENT - SAVE ANSWER
# =============================================================

@frappe.whitelist()
def save_mi_answer(
    item_name,
    score
):

    student = get_current_student_id()

    if not item_name:
        frappe.throw(
            "Assessment item is required"
        )

    score = str(score)

    if score not in [
        "1",
        "2",
        "3",
        "4",
    ]:
        frappe.throw(
            "Invalid score. Score must be between 1 and 4."
        )

    assessment_name = frappe.db.get_value(
        "MI Assessment",
        {
            "student": student
        },
        "name",
        order_by="creation desc"
    )

    if not assessment_name:
        frappe.throw(
            "MI Assessment not found for this student"
        )

    assessment = frappe.get_doc(
        "MI Assessment",
        assessment_name
    )

    item = None

    for row in assessment.assessment_items:

        if row.name == item_name:
            item = row
            break

    if not item:
        frappe.throw(
            "Assessment item not found"
        )

    item.score = score

    if assessment.assessment_status == "Not Started":

        assessment.assessment_status = (
            "In Progress"
        )

        assessment.started_on = (
            now_datetime()
        )

    assessment.save(
        ignore_permissions=True
    )

    frappe.db.commit()

    return {

        "success": True,

        "assessment":
            assessment.name,

        "item":
            item.name,

        "score":
            int(score),
    }


# =============================================================
# MI ASSESSMENT - SUBMIT
# =============================================================

@frappe.whitelist()
def submit_mi_assessment(
    assessment,
    answers
):

    if not assessment:
        frappe.throw(
            "Assessment is required"
        )

    if not answers:
        frappe.throw(
            "Answers are required"
        )

    student = get_current_student_id()

    assessment_doc = frappe.get_doc(
        "MI Assessment",
        assessment
    )

    if assessment_doc.student != student:
        frappe.throw(
            "You are not authorized to submit this assessment"
        )

    if assessment_doc.assessment_status == "Completed":
        frappe.throw(
            "This MI Assessment has already been completed"
        )

    if isinstance(answers, str):

        try:
            answers = json.loads(answers)

        except Exception:
            frappe.throw(
                "Invalid answers format"
            )

    if not isinstance(answers, list):
        frappe.throw(
            "Answers must be a list"
        )

    answer_map = {}

    for item in answers:

        if not isinstance(item, dict):
            continue

        question_name = (
            item.get("question")
            or item.get("name")
        )

        score = item.get("score")

        if not question_name:
            continue

        try:
            score = int(score)

        except Exception:
            frappe.throw(
                "Each answer score must be between 1 and 4"
            )

        if score not in [1, 2, 3, 4]:
            frappe.throw(
                "Each answer score must be between 1 and 4"
            )

        answer_map[
            question_name
        ] = score

    questions = (
        assessment_doc.assessment_items
    )

    if not questions:
        frappe.throw(
            "No MI Assessment questions found"
        )

    unanswered = []

    for row in questions:

        if row.name not in answer_map:

            unanswered.append(
                row.idx
            )

    if unanswered:

        frappe.throw(
            "Please answer all questions. "
            "Unanswered question numbers: "
            + ", ".join(
                str(x)
                for x in unanswered
            )
        )

    domain_scores = {

        "Linguistic": [],

        "Logical Mathematical": [],

        "Spatial": [],

        "Bodily Kinesthetic": [],

        "Musical": [],

        "Interpersonal": [],

        "Intrapersonal": [],

        "Naturalistic": [],
    }

    for row in questions:

        score = answer_map.get(
            row.name
        )

        row.score = str(score)

        if row.domain in domain_scores:

            domain_scores[
                row.domain
            ].append(score)

    domain_averages = {}
    domain_percentages = {}

    for domain, scores in domain_scores.items():

        if scores:

            average = (
                sum(scores)
                / len(scores)
            )

            percentage = (
                average
                / 4
                * 100
            )

        else:

            average = 0
            percentage = 0

        domain_averages[
            domain
        ] = round(
            average,
            2
        )

        domain_percentages[
            domain
        ] = round(
            percentage,
            2
        )

    total_score = sum(
        answer_map.values()
    )

    total_questions = len(
        questions
    )

    max_score = (
        total_questions * 4
    )

    percentage = (
        total_score
        / max_score
        * 100
    )

    top_mi_domain = max(
        domain_averages,
        key=domain_averages.get
    )

    top_average = domain_averages[
        top_mi_domain
    ]

    if top_average >= 3:
        profile_band = "High"

    elif top_average >= 2:
        profile_band = "Moderate"

    else:
        profile_band = "Emerging"

    # ---------------------------------------------------------
    # Save MI fields
    # ---------------------------------------------------------

    assessment_doc.assessment_status = (
        "Completed"
    )

    assessment_doc.completed_on = (
        now_datetime()
    )

    assessment_doc.total_score = (
        total_score
    )

    assessment_doc.percentage = (
        round(
            percentage,
            2
        )
    )

    assessment_doc.top_mi_domain = (
        top_mi_domain
    )

    assessment_doc.profile_band = (
        profile_band
    )

    field_map = {

        "Linguistic":
            (
                "linguistic_average",
                "linguistic_percentage"
            ),

        "Logical Mathematical":
            (
                "logical_mathematical_average",
                "logical_mathematical_percentage"
            ),

        "Spatial":
            (
                "spatial_average",
                "spatial_percentage"
            ),

        "Bodily Kinesthetic":
            (
                "bodily_kinesthetic_average",
                "bodily_kinesthetic_percentage"
            ),

        "Musical":
            (
                "musical_average",
                "musical_percentage"
            ),

        "Interpersonal":
            (
                "interpersonal_average",
                "interpersonal_percentage"
            ),

        "Intrapersonal":
            (
                "intrapersonal_average",
                "intrapersonal_percentage"
            ),

        "Naturalistic":
            (
                "naturalistic_average",
                "naturalistic_percentage"
            ),
    }

    for domain, fields in field_map.items():

        avg_field, percentage_field = fields

        setattr(
            assessment_doc,
            avg_field,
            domain_averages[domain]
        )

        setattr(
            assessment_doc,
            percentage_field,
            domain_percentages[domain]
        )

    assessment_doc.save(
        ignore_permissions=True
    )

    frappe.db.commit()

    career_report = _generate_career_report_if_ready(student)
    frappe.db.commit()

    return {

        "success": True,

        "message":
            "MI Assessment submitted successfully",

        "assessment":
            assessment_doc.name,

        "student":
            student,

        "status":
            assessment_doc.assessment_status,

        "total_score":
            total_score,

        "percentage":
            round(
                percentage,
                2
            ),

        "top_mi_domain":
            top_mi_domain,

        "profile_band":
            profile_band,

        "domain_averages":
            domain_averages,

        "domain_percentages":
            domain_percentages,

        "completed_on":
            assessment_doc.completed_on,

        "career_report":
            career_report,
    }


# =============================================================
# MI ASSESSMENT - COMPLETE
# =============================================================

@frappe.whitelist()
def complete_mi_assessment():

    student = get_current_student_id()

    assessment_name = frappe.db.get_value(
        "MI Assessment",
        {
            "student": student
        },
        "name",
        order_by="creation desc"
    )

    if not assessment_name:
        frappe.throw(
            "MI Assessment not found for this student"
        )

    assessment = frappe.get_doc(
        "MI Assessment",
        assessment_name
    )

    total_items = len(
        assessment.assessment_items
    )

    answered_items = 0

    for row in assessment.assessment_items:

        if row.score:
            answered_items += 1

    if answered_items != total_items:

        frappe.throw(
            f"Please answer all questions. "
            f"{answered_items} of {total_items} answered."
        )

    domains = {}

    for row in assessment.assessment_items:

        if not row.domain:
            continue

        if row.domain not in domains:
            domains[row.domain] = []

        domains[row.domain].append(
            float(row.score)
        )

    domain_averages = {}

    for domain, scores in domains.items():

        domain_averages[domain] = (
            sum(scores) / len(scores)
        )

    field_map = {

        "Linguistic":
            "linguistic_average",

        "Logical Mathematical":
            "logical_mathematical_average",

        "Spatial":
            "spatial_average",

        "Bodily Kinesthetic":
            "bodily_kinesthetic_average",

        "Musical":
            "musical_average",

        "Interpersonal":
            "interpersonal_average",

        "Intrapersonal":
            "intrapersonal_average",

        "Naturalistic":
            "naturalistic_average",
    }

    for domain, average in domain_averages.items():

        fieldname = field_map.get(domain)

        if fieldname:

            setattr(
                assessment,
                fieldname,
                round(average, 2)
            )

    total_score = sum(
        float(row.score)
        for row in assessment.assessment_items
    )

    assessment.total_score = total_score

    if total_items:

        assessment.percentage = round(
            (
                total_score
                / (total_items * 4)
            ) * 100,
            2
        )

    if domain_averages:

        sorted_domains = sorted(
            domain_averages.items(),
            key=lambda x: x[1],
            reverse=True
        )

        assessment.top_mi_domain = (
            sorted_domains[0][0]
        )

        top_average = sorted_domains[0][1]

        if top_average >= 3:
            assessment.profile_band = "High"

        elif top_average >= 2:
            assessment.profile_band = "Moderate"

        else:
            assessment.profile_band = "Emerging"

    assessment.assessment_status = (
        "Completed"
    )

    assessment.completed_on = (
        now_datetime()
    )

    assessment.save(
        ignore_permissions=True
    )

    frappe.db.commit()

    return {

        "success": True,

        "assessment":
            assessment.name,

        "student":
            student,

        "status":
            assessment.assessment_status,

        "total_score":
            assessment.total_score,

        "percentage":
            assessment.percentage,

        "top_mi_domain":
            assessment.top_mi_domain,

        "profile_band":
            assessment.profile_band,
    }


# =============================================================
# RIASEC GET
# =============================================================

@frappe.whitelist()
def get_riasec_assessment():

    student = get_current_student_id()

    assessment_name = frappe.db.get_value(
        "RIASEC Assessment",
        {
            "student": student
        },
        "name",
        order_by="creation desc"
    )

    if not assessment_name:
        frappe.throw(
            "RIASEC Assessment not found for this student"
        )

    assessment = frappe.get_doc(
        "RIASEC Assessment",
        assessment_name
    )

    questions = []

    for row in assessment.assessment_items:

        questions.append({

            "name":
                row.name,

            "question_no":
                row.idx,

            "question":
                row.question,

            "domain":
                row.domain,

            "score":
                int(row.score)
                if row.score
                else None,
        })

    return {

        "success": True,

        "assessment":
            assessment.name,

        "student":
            student,

        "status":
            assessment.assessment_status,

        "started_on":
            assessment.started_on,

        "completed_on":
            assessment.completed_on,

        "realistic_average":
            assessment.realistic_average,

        "realistic_percentage":
            assessment.realistic_percentage,

        "investigative_average":
            assessment.investigative_average,

        "investigative_percentage":
            assessment.investigative_percentage,

        "artistic_average":
            assessment.artistic_average,

        "artistic_percentage":
            assessment.artistic_percentage,

        "social_average":
            assessment.social_average,

        "social_percentage":
            assessment.social_percentage,

        "enterprising_average":
            assessment.enterprising_average,

        "enterprising_percentage":
            assessment.enterprising_percentage,

        "conventional_average":
            assessment.conventional_average,

        "conventional_percentage":
            assessment.conventional_percentage,

        "holland_code":
            assessment.holland_code,

        "top_riasec_domain":
            assessment.top_riasec_domain,

        "second_riasec_domain":
            assessment.second_riasec_domain,

        "third_riasec_domain":
            assessment.third_riasec_domain,

        "profile_band":
            assessment.profile_band,

        "questions":
            questions,

        "count":
            len(questions),
    }


# =============================================================
# RIASEC START
# =============================================================

@frappe.whitelist()
def start_riasec_assessment():

    student = get_current_student_id()

    assessment_name = frappe.db.get_value(
        "RIASEC Assessment",
        {
            "student": student
        },
        "name",
        order_by="creation desc"
    )

    if not assessment_name:

        assessment = frappe.get_doc({

            "doctype":
                "RIASEC Assessment",

            "student":
                student,

            "assessment_status":
                "Not Started",
        })

        populate_assessment_questions(assessment)

        assessment.insert(
            ignore_permissions=True
        )

    else:

        assessment = frappe.get_doc(
            "RIASEC Assessment",
            assessment_name
        )

        if not assessment.assessment_items:
            populate_assessment_questions(assessment)
            assessment.save(ignore_permissions=True)

    if assessment.assessment_status == "Completed":

        return {

            "success": True,

            "message":
                "RIASEC Assessment already completed",

            "assessment":
                assessment.name,

            "student":
                student,

            "status":
                "Completed",

            "completed_on":
                assessment.completed_on,

            "holland_code":
                assessment.holland_code,

            "top_riasec_domain":
                assessment.top_riasec_domain,

            "second_riasec_domain":
                assessment.second_riasec_domain,

            "third_riasec_domain":
                assessment.third_riasec_domain,

            "domain_averages": {

                "Realistic":
                    assessment.realistic_average,

                "Investigative":
                    assessment.investigative_average,

                "Artistic":
                    assessment.artistic_average,

                "Social":
                    assessment.social_average,

                "Enterprising":
                    assessment.enterprising_average,

                "Conventional":
                    assessment.conventional_average,
            },

            "domain_percentages": {

                "Realistic":
                    assessment.realistic_percentage,

                "Investigative":
                    assessment.investigative_percentage,

                "Artistic":
                    assessment.artistic_percentage,

                "Social":
                    assessment.social_percentage,

                "Enterprising":
                    assessment.enterprising_percentage,

                "Conventional":
                    assessment.conventional_percentage,
            },
        }

    if assessment.assessment_status == "Not Started":

        assessment.assessment_status = (
            "In Progress"
        )

        assessment.started_on = (
            now_datetime()
        )

        assessment.save(
            ignore_permissions=True
        )

        frappe.db.commit()

    return {

        "success": True,

        "message":
            "RIASEC Assessment started successfully",

        "assessment":
            assessment.name,

        "student":
            student,

        "status":
            assessment.assessment_status,

        "started_on":
            assessment.started_on,

        "question_count":
            len(
                assessment.assessment_items
            ),
    }


# =============================================================
# RIASEC SAVE ANSWER
# =============================================================

@frappe.whitelist()
def save_riasec_answer(
    item_name,
    score
):

    student = get_current_student_id()

    if not item_name:
        frappe.throw(
            "Assessment item is required"
        )

    score = str(score)

    if score not in [
        "1",
        "2",
        "3",
        "4",
    ]:
        frappe.throw(
            "Invalid score"
        )

    item = frappe.db.get_value(
        "RIASEC Assessment Item",
        item_name,
        [
            "name",
            "parent",
            "parenttype",
        ],
        as_dict=True
    )

    if not item:
        frappe.throw(
            "RIASEC assessment item not found"
        )

    if item.parenttype != "RIASEC Assessment":
        frappe.throw(
            "Invalid assessment item"
        )

    assessment = frappe.get_doc(
        "RIASEC Assessment",
        item.parent
    )

    if assessment.student != student:
        frappe.throw(
            "You are not authorized to update this assessment"
        )

    if assessment.assessment_status == "Completed":
        frappe.throw(
            "This RIASEC Assessment has already been completed"
        )

    frappe.db.set_value(
        "RIASEC Assessment Item",
        item.name,
        "score",
        score
    )

    if assessment.assessment_status == "Not Started":

        assessment.db_set(
            "assessment_status",
            "In Progress"
        )

        assessment.db_set(
            "started_on",
            now_datetime()
        )

    frappe.db.commit()

    return {

        "success": True,

        "item":
            item.name,

        "score":
            score,

        "assessment":
            assessment.name,

        "student":
            student,
    }


# =============================================================
# RIASEC SUBMIT
# =============================================================

@frappe.whitelist()
def submit_riasec_assessment(
    assessment,
    answers
):

    if not assessment:
        frappe.throw(
            "Assessment is required"
        )

    if not answers:
        frappe.throw(
            "Answers are required"
        )

    student = get_current_student_id()

    assessment_doc = frappe.get_doc(
        "RIASEC Assessment",
        assessment
    )

    if assessment_doc.student != student:
        frappe.throw(
            "You are not authorized to submit this assessment"
        )

    if assessment_doc.assessment_status == "Completed":
        frappe.throw(
            "This RIASEC Assessment has already been completed"
        )

    if isinstance(answers, str):

        try:
            answers = json.loads(answers)

        except Exception:
            frappe.throw(
                "Invalid answers format"
            )

    if not isinstance(answers, list):
        frappe.throw(
            "Answers must be a list"
        )

    answer_map = {}

    for item in answers:

        if not isinstance(item, dict):
            continue

        question_name = (
            item.get("question")
            or item.get("name")
        )

        score = item.get("score")

        if not question_name:
            continue

        try:
            score = int(score)

        except Exception:
            frappe.throw(
                "Each answer score must be between 1 and 4"
            )

        if score not in [1, 2, 3, 4]:
            frappe.throw(
                "Each answer score must be between 1 and 4"
            )

        answer_map[
            question_name
        ] = score

    questions = (
        assessment_doc.assessment_items
    )

    if not questions:
        frappe.throw(
            "No RIASEC Assessment questions found"
        )

    unanswered = []

    for row in questions:

        if row.name not in answer_map:

            unanswered.append(
                row.idx
            )

    if unanswered:

        frappe.throw(
            "Please answer all questions. "
            "Unanswered question numbers: "
            + ", ".join(
                str(x)
                for x in unanswered
            )
        )

    domain_scores = {

        "Realistic": [],

        "Investigative": [],

        "Artistic": [],

        "Social": [],

        "Enterprising": [],

        "Conventional": [],
    }

    for row in questions:

        score = answer_map.get(
            row.name
        )

        row.score = str(score)

        if row.domain in domain_scores:

            domain_scores[
                row.domain
            ].append(score)

    domain_averages = {}
    domain_percentages = {}

    for domain, scores in domain_scores.items():

        if scores:

            average = (
                sum(scores)
                / len(scores)
            )

            percentage = (
                average
                / 4
                * 100
            )

        else:

            average = 0
            percentage = 0

        domain_averages[
            domain
        ] = round(
            average,
            2
        )

        domain_percentages[
            domain
        ] = round(
            percentage,
            2
        )

    domain_codes = {

        "Realistic": "R",

        "Investigative": "I",

        "Artistic": "A",

        "Social": "S",

        "Enterprising": "E",

        "Conventional": "C",
    }

    domain_order = [

        "Realistic",

        "Investigative",

        "Artistic",

        "Social",

        "Enterprising",

        "Conventional",
    ]

    sorted_domains = sorted(

        domain_averages.items(),

        key=lambda item: (
            -item[1],
            domain_order.index(
                item[0]
            )
        )
    )

    top_three = [
        domain
        for domain, average
        in sorted_domains[:3]
    ]

    top_riasec_domain = (
        top_three[0]
        if len(top_three) >= 1
        else None
    )

    second_riasec_domain = (
        top_three[1]
        if len(top_three) >= 2
        else None
    )

    third_riasec_domain = (
        top_three[2]
        if len(top_three) >= 3
        else None
    )

    holland_code = "".join(
        domain_codes[domain]
        for domain in top_three
    )

    top_average = 0

    if top_riasec_domain:

        top_average = (
            domain_averages[
                top_riasec_domain
            ]
        )

    if top_average >= 3:

        profile_band = "High"

    elif top_average >= 2:

        profile_band = "Moderate"

    else:

        profile_band = "Emerging"

    assessment_doc.assessment_status = (
        "Completed"
    )

    assessment_doc.completed_on = (
        now_datetime()
    )

    field_map = {

        "Realistic":
            (
                "realistic_average",
                "realistic_percentage"
            ),

        "Investigative":
            (
                "investigative_average",
                "investigative_percentage"
            ),

        "Artistic":
            (
                "artistic_average",
                "artistic_percentage"
            ),

        "Social":
            (
                "social_average",
                "social_percentage"
            ),

        "Enterprising":
            (
                "enterprising_average",
                "enterprising_percentage"
            ),

        "Conventional":
            (
                "conventional_average",
                "conventional_percentage"
            ),
    }

    for domain, fields in field_map.items():

        avg_field, percentage_field = fields

        setattr(
            assessment_doc,
            avg_field,
            domain_averages[domain]
        )

        setattr(
            assessment_doc,
            percentage_field,
            domain_percentages[domain]
        )

    assessment_doc.holland_code = (
        holland_code
    )

    assessment_doc.top_riasec_domain = (
        top_riasec_domain
    )

    assessment_doc.second_riasec_domain = (
        second_riasec_domain
    )

    assessment_doc.third_riasec_domain = (
        third_riasec_domain
    )

    assessment_doc.profile_band = (
        profile_band
    )

    assessment_doc.save(
        ignore_permissions=True
    )

    frappe.db.commit()

    return {

        "success": True,

        "message":
            "RIASEC Assessment submitted successfully",

        "assessment":
            assessment_doc.name,

        "student":
            student,

        "status":
            assessment_doc.assessment_status,

        "completed_on":
            assessment_doc.completed_on,

        "holland_code":
            holland_code,

        "top_riasec_domain":
            top_riasec_domain,

        "second_riasec_domain":
            second_riasec_domain,

        "third_riasec_domain":
            third_riasec_domain,

        "profile_band":
            profile_band,

        "domain_averages":
            domain_averages,

        "domain_percentages":
            domain_percentages,
    }


# =============================================================
# RIASEC COMPLETE
# =============================================================

@frappe.whitelist()
def complete_riasec_assessment():

    student = get_current_student_id()

    assessment_name = frappe.db.get_value(
        "RIASEC Assessment",
        {
            "student": student
        },
        "name",
        order_by="creation desc"
    )

    if not assessment_name:
        frappe.throw(
            "RIASEC Assessment not found for this student"
        )

    assessment = frappe.get_doc(
        "RIASEC Assessment",
        assessment_name
    )

    unanswered = []

    for row in assessment.assessment_items:

        if not row.score:
            unanswered.append(
                row.idx
            )

    if unanswered:

        frappe.throw(
            "Please answer all 42 questions before submitting."
        )

    assessment.db_set(
        "assessment_status",
        "Completed"
    )

    assessment.db_set(
        "completed_on",
        now_datetime()
    )

    frappe.db.commit()

    return {

        "success": True,

        "assessment":
            assessment.name,

        "student":
            student,

        "status":
            "Completed",
    }

# =============================================================
# COMPLETE STUDENT DASHBOARD
# =============================================================

@frappe.whitelist()
def get_student_dashboard_full():

    student = get_current_student_id()

    # ---------------------------------------------------------
    # STUDENT PROFILE
    # ---------------------------------------------------------

    student_doc = frappe.db.get_value(
        "Student",
        student,
        [
            "name",
            "full_name",
            "last_name",
            "email",
            "phone",
            "class",
            "city",
            "school",
            "gender",
            "parent_profile",
        ],
        as_dict=True
    )

    if not student_doc:
        frappe.throw("Student Profile not found")

    # ---------------------------------------------------------
    # CONSENT
    # ---------------------------------------------------------

    consent = frappe.db.get_value(
        "Guardian Consent",
        {
            "student": student
        },
        [
            "name",
            "consent_status",
            "consent_date",
            "assessment_participation",
            "report_generation",
            "share_report_with_navigator",
            "anonymised_programme_statistics",
        ],
        as_dict=True,
        order_by="creation desc"
    )

    if not consent:
        consent = {
            "name": None,
            "consent_status": "Pending",
            "consent_date": None,
            "assessment_participation": 0,
            "report_generation": 0,
            "share_report_with_navigator": 0,
            "anonymised_programme_statistics": 0,
        }

    # ---------------------------------------------------------
    # MI ASSESSMENT
    # ---------------------------------------------------------

    mi = None

    if frappe.db.exists(
        "DocType",
        "MI Assessment"
    ):

        mi = frappe.db.get_value(
            "MI Assessment",
            {
                "student": student
            },
            [
                "name",
                "assessment_status",
                "started_on",
                "completed_on",
                "total_score",
                "percentage",
                "top_mi_domain",
                "profile_band",
            ],
            as_dict=True,
            order_by="creation desc"
        )

    if not mi:

        mi = {
            "name": None,
            "assessment_status": "Not Started",
            "started_on": None,
            "completed_on": None,
            "total_score": 0,
            "percentage": 0,
            "top_mi_domain": None,
            "profile_band": None,
        }

    # ---------------------------------------------------------
    # RIASEC ASSESSMENT
    # ---------------------------------------------------------

    riasec = None

    if frappe.db.exists(
        "DocType",
        "RIASEC Assessment"
    ):

        riasec = frappe.db.get_value(
            "RIASEC Assessment",
            {
                "student": student
            },
            [
                "name",
                "assessment_status",
                "started_on",
                "completed_on",
                "holland_code",
                "top_riasec_domain",
                "second_riasec_domain",
                "third_riasec_domain",
                "profile_band",
            ],
            as_dict=True,
            order_by="creation desc"
        )

    if not riasec:

        riasec = {
            "name": None,
            "assessment_status": "Not Started",
            "started_on": None,
            "completed_on": None,
            "holland_code": None,
            "top_riasec_domain": None,
            "second_riasec_domain": None,
            "third_riasec_domain": None,
            "profile_band": None,
        }

    # ---------------------------------------------------------
    # ASSIGNMENTS
    # ---------------------------------------------------------

    assignments = []

    if frappe.db.exists(
        "DocType",
        "JCNP Assignment"
    ):

        assignments = frappe.get_all(
            "JCNP Assignment",
            filters={
                "assigned_to": student,
                "status": "Published",
            },
            fields=[
                "name",
                "assignment_title",
                "description",
                "due_date",
                "status",
            ],
            order_by="due_date asc"
        )

        for assignment in assignments:

            submission = None

            if frappe.db.exists(
                "DocType",
                "JCNP Assignment Submission"
            ):

                submission = frappe.db.get_value(
                    "JCNP Assignment Submission",
                    {
                        "assignment":
                            assignment.name,

                        "student":
                            student,
                    },
                    [
                        "name",
                        "status",
                        "submitted_on",
                    ],
                    as_dict=True
                )

            if submission:

                assignment["submission"] = (
                    submission.name
                )

                assignment["submission_status"] = (
                    submission.status
                )

                assignment["submitted_on"] = (
                    submission.submitted_on
                )

            else:

                assignment["submission"] = None

                assignment["submission_status"] = (
                    "Not Submitted"
                )

                assignment["submitted_on"] = None

    # ---------------------------------------------------------
    # ASSIGNMENT COUNTS
    # ---------------------------------------------------------

    assignment_count = len(assignments)

    submitted_assignment_count = sum(
        1
        for assignment in assignments
        if assignment.get(
            "submission_status"
        ) == "Submitted"
    )

    pending_assignment_count = (
        assignment_count
        - submitted_assignment_count
    )

    # ---------------------------------------------------------
    # REPORTS
    # ---------------------------------------------------------

    reports = []
    report_doctype = None

    for doctype in [
        "JCNP Report",
        "Career Report",
        "Student Report",
    ]:

        if frappe.db.exists(
            "DocType",
            doctype
        ):

            report_doctype = doctype
            break

    if report_doctype:

        reports = frappe.get_all(
            report_doctype,
            filters={
                "student": student
            },
            fields=[
                "name",
                "creation",
            ],
            order_by="creation desc"
        )

    # ---------------------------------------------------------
    # OVERALL PROGRESS
    # ---------------------------------------------------------

    progress_items = []

    if consent.get("consent_status") == "Given":
        progress_items.append(1)

    if mi.get("assessment_status") == "Completed":
        progress_items.append(1)

    if riasec.get("assessment_status") == "Completed":
        progress_items.append(1)

    if assignment_count > 0:
        if submitted_assignment_count == assignment_count:
            progress_items.append(1)

    if reports:
        progress_items.append(1)

    total_progress_steps = 5

    completed_progress_steps = len(
        progress_items
    )

    progress_percentage = round(
        (
            completed_progress_steps
            / total_progress_steps
        ) * 100,
        2
    )

    # ---------------------------------------------------------
    # NEXT ACTION
    # ---------------------------------------------------------

    next_action = None
    next_action_url = None

    if consent.get("consent_status") != "Given":

        next_action = (
            "Guardian consent is pending"
        )

        next_action_url = (
            "/parent-consent"
        )

    elif mi.get("assessment_status") != "Completed":

        next_action = (
            "Complete your MI Assessment"
        )

        next_action_url = (
            "/mi-assessment"
        )

    elif riasec.get("assessment_status") != "Completed":

        next_action = (
            "Complete your RIASEC Assessment"
        )

        next_action_url = (
            "/riasec-assessment"
        )

    elif pending_assignment_count > 0:

        next_action = (
            "Complete your pending assignment"
        )

        next_action_url = (
            "/assignments"
        )

    elif not reports:

        next_action = (
            "Your career report is being prepared"
        )

        next_action_url = (
            "/reports"
        )

    else:

        next_action = (
            "Your JCNP journey is up to date"
        )

        next_action_url = (
            "/desk/student-dashboard"
        )

    # ---------------------------------------------------------
    # RETURN
    # ---------------------------------------------------------

    return {

        "success": True,

        "account_type": "Student",

        # -----------------------------------------------------
        # PROFILE
        # -----------------------------------------------------

        "student": student_doc,

        # -----------------------------------------------------
        # CONSENT
        # -----------------------------------------------------

        "consent": consent,

        # -----------------------------------------------------
        # ASSESSMENTS
        # -----------------------------------------------------

        "mi": mi,

        "riasec": riasec,

        # -----------------------------------------------------
        # ASSIGNMENTS
        # -----------------------------------------------------

        "assignments": assignments,

        "assignment_count":
            assignment_count,

        "submitted_assignment_count":
            submitted_assignment_count,

        "pending_assignment_count":
            pending_assignment_count,

        # -----------------------------------------------------
        # REPORTS
        # -----------------------------------------------------

        "reports": reports,

        "report_count":
            len(reports),

        # -----------------------------------------------------
        # PROGRESS
        # -----------------------------------------------------

        "progress": {

            "completed_steps":
                completed_progress_steps,

            "total_steps":
                total_progress_steps,

            "percentage":
                progress_percentage,
        },

        # -----------------------------------------------------
        # NEXT ACTION
        # -----------------------------------------------------

        "next_action":
            next_action,

        "next_action_url":
            next_action_url,
    }
@frappe.whitelist()
def submit_riasec_assessment(
    assessment,
    answers
):

    if not assessment:
        frappe.throw(
            "Assessment is required"
        )

    if not answers:
        frappe.throw(
            "Answers are required"
        )

    student = get_current_student_id()

    assessment_doc = frappe.get_doc(
        "RIASEC Assessment",
        assessment
    )

    if assessment_doc.student != student:
        frappe.throw(
            "You are not authorized to submit this assessment"
        )

    if assessment_doc.assessment_status == "Completed":
        frappe.throw(
            "This RIASEC Assessment has already been completed"
        )

    # ---------------------------------------------------------
    # Convert answers JSON string to list
    # ---------------------------------------------------------

    if isinstance(answers, str):

        try:
            answers = json.loads(answers)

        except Exception:
            frappe.throw(
                "Invalid answers format"
            )

    if not isinstance(answers, list):
        frappe.throw(
            "Answers must be a list"
        )

    # ---------------------------------------------------------
    # Prepare answer map
    # ---------------------------------------------------------

    answer_map = {}

    for item in answers:

        if not isinstance(item, dict):
            continue

        question_name = (
            item.get("question")
            or item.get("name")
        )

        score = item.get("score")

        if not question_name:
            continue

        try:
            score = int(score)

        except Exception:
            frappe.throw(
                "Each answer score must be between 1 and 4"
            )

        if score not in [1, 2, 3, 4]:
            frappe.throw(
                "Each answer score must be between 1 and 4"
            )

        answer_map[
            question_name
        ] = score

    # ---------------------------------------------------------
    # Get assessment questions
    # ---------------------------------------------------------

    questions = (
        assessment_doc.assessment_items
    )

    if not questions:
        frappe.throw(
            "No RIASEC Assessment questions found"
        )

    # ---------------------------------------------------------
    # Check unanswered questions
    # ---------------------------------------------------------

    unanswered = []

    for row in questions:

        if row.name not in answer_map:

            unanswered.append(
                row.idx
            )

    if unanswered:

        frappe.throw(
            "Please answer all questions. "
            "Unanswered question numbers: "
            + ", ".join(
                str(x)
                for x in unanswered
            )
        )

    # ---------------------------------------------------------
    # Domain scores
    # ---------------------------------------------------------

    domain_scores = {

        "Realistic": [],

        "Investigative": [],

        "Artistic": [],

        "Social": [],

        "Enterprising": [],

        "Conventional": [],
    }

    # ---------------------------------------------------------
    # Save scores into assessment items
    # ---------------------------------------------------------

    for row in questions:

        score = answer_map.get(
            row.name
        )

        row.score = str(score)

        if row.domain in domain_scores:

            domain_scores[
                row.domain
            ].append(score)

    # ---------------------------------------------------------
    # Calculate domain averages and percentages
    # ---------------------------------------------------------

    domain_averages = {}
    domain_percentages = {}

    for domain, scores in domain_scores.items():

        if scores:

            average = (
                sum(scores)
                / len(scores)
            )

            percentage = (
                average
                / 4
                * 100
            )

        else:

            average = 0
            percentage = 0

        domain_averages[
            domain
        ] = round(
            average,
            2
        )

        domain_percentages[
            domain
        ] = round(
            percentage,
            2
        )

    # ---------------------------------------------------------
    # RIASEC domain codes
    # ---------------------------------------------------------

    domain_codes = {

        "Realistic": "R",

        "Investigative": "I",

        "Artistic": "A",

        "Social": "S",

        "Enterprising": "E",

        "Conventional": "C",
    }

    # ---------------------------------------------------------
    # Domain order for tie-breaking
    # ---------------------------------------------------------

    domain_order = [

        "Realistic",

        "Investigative",

        "Artistic",

        "Social",

        "Enterprising",

        "Conventional",
    ]

    # ---------------------------------------------------------
    # Sort domains
    # ---------------------------------------------------------

    sorted_domains = sorted(

        domain_averages.items(),

        key=lambda item: (
            -item[1],
            domain_order.index(
                item[0]
            )
        )
    )

    # ---------------------------------------------------------
    # Top 3 RIASEC domains
    # ---------------------------------------------------------

    top_three = [
        domain
        for domain, average
        in sorted_domains[:3]
    ]

    top_riasec_domain = (
        top_three[0]
        if len(top_three) >= 1
        else None
    )

    second_riasec_domain = (
        top_three[1]
        if len(top_three) >= 2
        else None
    )

    third_riasec_domain = (
        top_three[2]
        if len(top_three) >= 3
        else None
    )

    # ---------------------------------------------------------
    # Holland Code
    # ---------------------------------------------------------

    holland_code = "".join(
        domain_codes[domain]
        for domain in top_three
    )

    # ---------------------------------------------------------
    # Profile Band
    # ---------------------------------------------------------

    top_average = 0

    if top_riasec_domain:

        top_average = (
            domain_averages[
                top_riasec_domain
            ]
        )

    if top_average >= 3:

        profile_band = "High"

    elif top_average >= 2:

        profile_band = "Moderate"

    else:

        profile_band = "Emerging"

    # ---------------------------------------------------------
    # Mark assessment completed
    # ---------------------------------------------------------

    assessment_doc.assessment_status = (
        "Completed"
    )

    assessment_doc.completed_on = (
        now_datetime()
    )

    # ---------------------------------------------------------
    # Field mapping
    # ---------------------------------------------------------

    field_map = {

        "Realistic":
            (
                "realistic_average",
                "realistic_percentage"
            ),

        "Investigative":
            (
                "investigative_average",
                "investigative_percentage"
            ),

        "Artistic":
            (
                "artistic_average",
                "artistic_percentage"
            ),

        "Social":
            (
                "social_average",
                "social_percentage"
            ),

        "Enterprising":
            (
                "enterprising_average",
                "enterprising_percentage"
            ),

        "Conventional":
            (
                "conventional_average",
                "conventional_percentage"
            ),
    }

    # ---------------------------------------------------------
    # Save domain results
    # ---------------------------------------------------------

    for domain, fields in field_map.items():

        avg_field, percentage_field = fields

        setattr(
            assessment_doc,
            avg_field,
            domain_averages[domain]
        )

        setattr(
            assessment_doc,
            percentage_field,
            domain_percentages[domain]
        )

    # ---------------------------------------------------------
    # Save RIASEC result
    # ---------------------------------------------------------

    assessment_doc.holland_code = (
        holland_code
    )

    assessment_doc.top_riasec_domain = (
        top_riasec_domain
    )

    assessment_doc.second_riasec_domain = (
        second_riasec_domain
    )

    assessment_doc.third_riasec_domain = (
        third_riasec_domain
    )

    assessment_doc.profile_band = (
        profile_band
    )

    # ---------------------------------------------------------
    # Save assessment
    # ---------------------------------------------------------

    assessment_doc.save(
        ignore_permissions=True
    )

    frappe.db.commit()

    career_report = _generate_career_report_if_ready(student)
    frappe.db.commit()

    assignment_result = None


    # ---------------------------------------------------------
    # Return result
    # ---------------------------------------------------------

    return {

        "success": True,

        "message":
            "RIASEC Assessment submitted successfully",

        "assessment":
            assessment_doc.name,

        "student":
            student,

        "status":
            assessment_doc.assessment_status,

        "completed_on":
            assessment_doc.completed_on,

        "holland_code":
            holland_code,

        "top_riasec_domain":
            top_riasec_domain,

        "second_riasec_domain":
            second_riasec_domain,

        "third_riasec_domain":
            third_riasec_domain,

        "profile_band":
            profile_band,

        "domain_averages":
            domain_averages,

        "domain_percentages":
            domain_percentages,

        "career_report":
            career_report,

        # -----------------------------------------------------
        # Automatically generated assignment
        # -----------------------------------------------------

        "assignment":
            assignment_result,
    }
def jcnp_login_redirect(login_manager):
    # `on_login` runs before Frappe creates the new session, so
    # frappe.session.user is still Guest here. LoginManager already has the
    # authenticated user and must be the source for role-based routing.
    user = getattr(login_manager, "user", None) or frappe.session.user

    if not user or user == "Guest":
        return

    roles = set(frappe.get_roles(user))

    if roles.intersection({"JCNP Admin", "JCNP Manager", "System Manager"}):
        route = "/desk/admin-dashboard"
    elif "JCNP Student" in roles:
        route = "/desk/student-dashboard"
    elif "JCNP Parent" in roles:
        route = "/desk/parent-dashboard"
    elif "JCNP Navigator" in roles:
        route = "/desk/navigator-dashboard"
    else:
        return

    # LoginManager.set_user_info reads this after the on_login hooks finish
    # and returns it as `redirect_to` in the same successful login response.
    frappe.cache.hset("redirect_after_login", user, route)
    frappe.local.response["redirect_to"] = route

@frappe.whitelist(allow_guest=True)
def get_jcnp_user_redirect():
    user = frappe.session.user

    if not user or user == "Guest":
        return {
            "route": "/jcnp-login"
        }

    roles = set(frappe.get_roles(user))

    if roles.intersection({"JCNP Admin", "JCNP Manager", "System Manager"}):
        return {
            "route": "/desk/admin-dashboard"
        }

    if "JCNP Student" in roles:
        return {
            "route": "/desk/student-dashboard"
        }

    if "JCNP Parent" in roles:
        return {
            "route": "/desk/parent-dashboard"
        }

    if "JCNP Navigator" in roles:
        return {
            "route": "/desk/navigator-dashboard"
        }

    return {
        "route": "/jcnp-login"
    }
