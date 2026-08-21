import frappe
import secrets
import json

from frappe.utils import add_to_date, now_datetime, get_datetime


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

        if user.user_type != "Website User":
            user.user_type = "Website User"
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

            "user_type": "Website User",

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

    if not email or not password:
        return

    email = email.strip().lower()

    portal_url = (
        frappe.utils.get_url()
        + "/jcnp-login"
    )

    account_type = (
        "Parent"
        if user_type == "Parent"
        else "Student"
    )

    context = {

        "first_name": first_name or "",

        "account_type": account_type,

        "email": email,

        "password": password,

        "portal_url": portal_url,
    }

    subject, message = render_jcnp_email_template(
        "JCNP Portal Login Credentials",
        context
    )

    frappe.sendmail(
        recipients=[
            email
        ],
        subject=subject,
        message=message,
        now=True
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

    if student_password:
        send_jcnp_login_credentials(
            email=registration.email_id,
            first_name=registration.first_name,
            password=student_password,
            user_type="Student"
        )

    if parent_password:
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
                "Login credentials have been emailed for newly created accounts."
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
            ["name", "assessment_status", "started_on", "completed_on"],
            as_dict=True,
            order_by="creation desc",
        ) or frappe._dict({"name": None, "assessment_status": "Not Started"})
        riasec = frappe.db.get_value(
            "RIASEC Assessment",
            {"student": student.name},
            ["name", "assessment_status", "started_on", "completed_on", "holland_code"],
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
                    "mobile_number", "qualification", "specialization", "status",
                ],
                as_dict=True,
            )
            if navigator:
                navigator["assignment_status"] = assignment.assignment_status
                navigator["assigned_on"] = assignment.assigned_on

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


def populate_assessment_questions(assessment):
    """Populate an empty MI/RIASEC assessment from existing question rows."""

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
    top_intelligences = sorted(
        [
            {"name": label, "percentage": float(mi.get(field) or 0)}
            for label, field in mi_domains
        ],
        key=lambda item: item["percentage"],
        reverse=True,
    )[:3] if mi.name else []

    riasec_domains = [
        ("Realistic", "R", "realistic_percentage"),
        ("Investigative", "I", "investigative_percentage"),
        ("Artistic", "A", "artistic_percentage"),
        ("Social", "S", "social_percentage"),
        ("Enterprising", "E", "enterprising_percentage"),
        ("Conventional", "C", "conventional_percentage"),
    ]
    top_interests = sorted(
        [
            {
                "name": label,
                "code": code,
                "percentage": float(riasec.get(field) or 0),
            }
            for label, code, field in riasec_domains
        ],
        key=lambda item: item["percentage"],
        reverse=True,
    )[:3] if riasec.name else []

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
                "languages", "availability", "status",
            ],
            as_dict=True,
        )
        if navigator:
            navigator["assignment"] = assignment

    sessions = frappe.get_all(
        "Navigation Session",
        filters={"student": student_name},
        fields=[
            "name", "navigator", "session_date", "start_time", "end_time",
            "session_mode", "status", "follow_up_required", "follow_up_date",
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
    first_session = sessions[0] if sessions else None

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
        "top_intelligences": top_intelligences,
        "top_interests": top_interests,
        "career_profile": career_profile,
        "navigator": navigator,
        "sessions": sessions,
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
# PORTAL DASHBOARD ROUTER
# =============================================================

@frappe.whitelist()
def get_portal_dashboard():

    user = get_current_user()

    roles = frappe.get_roles(user)

    if "JCNP Parent" in roles:

        data = get_parent_dashboard()

        data["redirect"] = (
            "/parent-dashboard"
        )

        data["user"] = user

        return data

    if "JCNP Student" in roles:

        data = get_student_dashboard()

        data["redirect"] = (
            "/student-dashboard"
        )

        data["user"] = user

        return data

    frappe.throw(
        "This account is not configured as a "
        "JCNP Student or Parent."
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
            "/student-dashboard"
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

    # =========================================================
    # AUTOMATICALLY GENERATE CAREER ASSIGNMENT
    # =========================================================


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

        # -----------------------------------------------------
        # Automatically generated assignment
        # -----------------------------------------------------

        "assignment":
            assignment_result,
    }
def jcnp_login_redirect(login_manager):
    user = frappe.session.user

    if user == "Guest":
        return

    roles = frappe.get_roles(user)

    if "JCNP Student" in roles:
        frappe.local.response["home_page"] = "/student-dashboard"
        return

    if "JCNP Parent" in roles:
        frappe.local.response["home_page"] = "/parent-dashboard"
        return

@frappe.whitelist()
def get_jcnp_user_redirect():
    user = frappe.session.user

    if not user or user == "Guest":
        return {
            "route": "/jcnp-login"
        }

    roles = frappe.get_roles(user)

    if "JCNP Student" in roles:
        return {
            "route": "/student-dashboard"
        }

    if "JCNP Parent" in roles:
        return {
            "route": "/parent-dashboard"
        }

    return {
        "route": "/jcnp-login"
    }
