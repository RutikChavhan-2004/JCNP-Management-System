"""JCNP business notifications through the installed frappe_whatsapp transport.

No credentials or HTTP transport live here. The durable outbox is committed with
business data; only a worker may insert an outgoing WhatsApp Message.
"""
import hashlib
import json
import re
from contextlib import contextmanager
from functools import wraps

import frappe
from frappe.utils import cint, now_datetime

ACCOUNT = "JCNP WhatsApp"
LOG = "JCNP WhatsApp Delivery"
# key: (existing/new settings switch, label, proposed Meta template)
EVENTS = {
    "registration": ("whatsapp_student_registration", "Interest registration received", "jcnp_registration_received"),
    "consent_request": ("whatsapp_parent_consent", "Guardian consent requested", "jcnp_guardian_consent"),
    "consent_approved": ("whatsapp_consent_approved", "Guardian consent approved", "jcnp_consent_approved"),
    "student_account": ("whatsapp_student_account", "Student account created", "jcnp_user_welcome"),
    "parent_account": ("whatsapp_parent_account", "Parent account created", "jcnp_user_welcome"),
    "navigator_account": ("whatsapp_navigator_account", "Navigator account activated", "jcnp_user_welcome"),
    "account_setup": ("whatsapp_login_credentials", "Account access ready (no password)", "jcnp_user_welcome"),
    "navigator_assignment": ("whatsapp_navigator_assignment", "Navigator assigned", "jcnp_navigator_assigned"),
    "mi_completed": ("whatsapp_mi_completed", "MI assessment completed", "jcnp_assessment_completed"),
    "riasec_completed": ("whatsapp_riasec_completed", "RIASEC assessment completed", "jcnp_assessment_completed"),
    "report_ready": ("whatsapp_report_ready", "Career report ready", "jcnp_career_report_ready"),
    "session_proposed": ("whatsapp_session_proposed", "Session proposed", "jcnp_session_proposed"),
    "session_confirmed": ("whatsapp_session_confirmed", "Session confirmed / scheduled", "jcnp_session_scheduled"),
    "session_rescheduled": ("whatsapp_session_rescheduled", "Session rescheduled", "jcnp_session_rescheduled"),
    "session_cancelled": ("whatsapp_session_cancelled", "Session cancelled", "jcnp_session_cancelled"),
    "session_completed": ("whatsapp_session_completed", "Session completed", "jcnp_session_completed"),
    "session_log_updated": ("whatsapp_session_log_updated", "Session log updated", "jcnp_session_log_updated"),
    "session_reminder": ("whatsapp_session_reminder", "Session reminder (24h / 1h)", "jcnp_session_reminder"),
}
PROFILE_FIELDS = {
    "Student": ("Student", "full_name", "phone"),
    "Parent": ("Parent Profile", "first_name", "mobile_no"),
    "Navigator": ("Navigator Profile", "navigator_name", "mobile_number"),
}


def normalize_phone(value, country_code="91"):
    raw = str(value or "").strip()
    if not raw:
        return ""
    if not re.fullmatch(r"\+?[\d\s().-]+", raw):
        raise ValueError("Invalid phone format")
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("00"):
        digits = digits[2:]
    elif not raw.startswith("+") and len(digits) == 10:
        digits = country_code + digits
    if not re.fullmatch(r"[1-9]\d{7,14}", digits):
        raise ValueError("Invalid international number")
    return digits


def allowed(settings, event):
    return bool(event in EVENTS and cint(settings.get("whatsapp_enabled"))
                and cint(settings.get(EVENTS[event][0])))


def require_admin():
    frappe.only_for(["System Manager", "JCNP Admin", "JCNP Manager"])


def safe_failure(message="WhatsApp notification could not be queued. Check JCNP WhatsApp Delivery."):
    # Never log caller locals, tokens, passwords, request bodies or exception text.
    try:
        frappe.log_error(title="JCNP WhatsApp", message=message)
    except Exception:
        pass


def isolated(function):
    """Even adapter/DB/broker errors must not roll back the business transaction."""
    @wraps(function)
    def wrapped(*args, **kwargs):
        saved = False
        try:
            if frappe.flags.get("jcnp_suppress_whatsapp") or frappe.flags.get("in_import") or frappe.flags.get("in_migrate") or frappe.flags.get("in_install"):
                return
            point = "jcnp_wa_" + frappe.generate_hash(length=10)
            # Also protects deployments before the targeted schema sync.
            if not cint(frappe.db.get_single_value("JCNP Settings", "whatsapp_enabled")):
                return
            frappe.db.savepoint(point)
            saved = True
            return function(*args, **kwargs)
        except Exception:
            if saved:
                try:
                    frappe.db.rollback(save_point=point)
                except Exception:
                    pass
            safe_failure()
    return wrapped


@contextmanager
def suppress_notifications():
    previous_whatsapp = frappe.flags.get("jcnp_suppress_whatsapp")
    previous_email = frappe.flags.get("jcnp_suppress_email")

    frappe.flags.jcnp_suppress_whatsapp = True
    frappe.flags.jcnp_suppress_email = True

    try:
        yield
    finally:
        frappe.flags.jcnp_suppress_whatsapp = previous_whatsapp
        frappe.flags.jcnp_suppress_email = previous_email


def suppress_import(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        with suppress_notifications():
            return function(*args, **kwargs)
    return wrapped


def delivery_key(event, doctype, name, role, recipient, template, occurrence=""):
    return hashlib.sha256(json.dumps(
        [event, doctype, name, role, recipient, template, str(occurrence)],
        separators=(",", ":"), ensure_ascii=True,
    ).encode()).hexdigest()


@isolated
def queue_event(event, doc, role, recipient, occurrence="", detail=""):
    settings = frappe.get_single("JCNP Settings")
    if not allowed(settings, event):
        return
    template = settings.get("wa_template_" + event) or ""
    key = delivery_key(event, doc.doctype, doc.name, role, recipient, template, occurrence)
    if frappe.db.exists(LOG, key):
        return key
    row = frappe.get_doc({
        "doctype": LOG, "name": key, "event": event,
        "reference_doctype": doc.doctype, "reference_name": doc.name,
        "recipient_role": role, "recipient_document": recipient or "",
        "template": template, "whatsapp_account": settings.whatsapp_account or ACCOUNT,
        "occurrence": str(occurrence), "detail": detail,
        "status": "Queued", "attempts": 0,
    })
    row.insert(ignore_permissions=True, set_name=key)
    frappe.db.after_commit.add(lambda: enqueue_delivery(key))
    return key


def enqueue_delivery(name):
    try:
        frappe.enqueue("jcnp_management.services.whatsapp.deliver", delivery=name, queue="short")
    except Exception:
        # The durable queued row will be picked up by dispatch_pending.
        safe_failure("WhatsApp worker unavailable; queued deliveries will be retried by the dispatcher.")


def dispatch_pending():
    """Transport recovery only; business reminder timing stays in its existing job."""
    if not frappe.db.exists("DocType", LOG):
        return
    for name in frappe.get_all(LOG, filters={"status": "Queued"}, pluck="name", limit_page_length=100):
        enqueue_delivery(name)


def validate_template(name, account):
    if not name or not frappe.db.exists("WhatsApp Templates", name):
        raise ValueError("Approved WhatsApp template is missing")
    template = frappe.get_doc("WhatsApp Templates", name)
    if str(template.status or "").upper() != "APPROVED":
        raise ValueError("Template is not approved")
    if template.whatsapp_account != account:
        raise ValueError("Template belongs to a different WhatsApp account")
    if not template.language_code or not (template.actual_name or template.template_name):
        raise ValueError("Template language/name is missing")
    # Installed plugin only includes body_param when sample_values is populated.
    if not template.sample_values or len(template.sample_values.split(",")) != 4:
        raise ValueError("Template needs four positional body samples")
    positions = set(re.findall(r"{{\s*(\d+)\s*}}", template.template or ""))
    if positions != {"1", "2", "3", "4"}:
        raise ValueError("Template body must contain positional parameters 1 to 4")
    if template.header_type not in (None, "", "TEXT") or "{{" in (template.header or "") or any(
        b.button_type != "Visit Website" or b.url_type != "Static" for b in template.buttons
    ):
        raise ValueError("Use a text template with body URL and optional static website button")
    return template


def validate_settings(settings):
    if not re.fullmatch(r"[1-9]\d{0,3}", settings.whatsapp_country_code or "91"):
        frappe.throw("Default country code must contain digits only")
    try:
        for phone in (settings.whatsapp_opted_in_numbers or "").splitlines():
            normalize_phone(phone, settings.whatsapp_country_code or "91")
    except ValueError:
        frappe.throw("Check the opted-in WhatsApp number format")
    if not cint(settings.whatsapp_enabled):
        return
    if settings.whatsapp_account != ACCOUNT or not frappe.db.exists("WhatsApp Account", ACCOUNT):
        frappe.throw("Select the existing JCNP WhatsApp account")
    if frappe.db.get_value("WhatsApp Account", ACCOUNT, "status") != "Active":
        frappe.throw("The existing JCNP WhatsApp account is inactive")
    for event in EVENTS:
        if allowed(settings, event):
            try:
                validate_template(settings.get("wa_template_" + event), ACCOUNT)
            except ValueError as exc:
                frappe.throw(f"{EVENTS[event][1]}: {exc}")


def recipient_context(row, source):
    role = row.recipient_role
    if source.doctype in ("Interest Registration", "Guardian Consent") and row.event in ("registration", "consent_request"):
        registration = source if source.doctype == "Interest Registration" else frappe.get_doc("Interest Registration", source.interest_registration)
        parent = role == "Parent"
        recipient_name = " ".join(filter(None, [
            registration.parent_first_name if parent else registration.first_name,
            registration.parent_last_name if parent else registration.last_name,
        ]))
        return (recipient_name,
                registration.parent_mobile_no if parent else registration.mobile_no,
                " ".join(filter(None, [registration.first_name, registration.last_name])))
    dt, name_field, phone_field = PROFILE_FIELDS[role]
    if not row.recipient_document or not frappe.db.exists(dt, row.recipient_document):
        return role, "", ""
    profile = frappe.get_doc(dt, row.recipient_document)
    recipient_name = profile.get(name_field) or role
    if role == "Parent":
        recipient_name = " ".join(filter(None, [profile.first_name, profile.last_name])) or role
    elif role == "Navigator":
        recipient_name = " ".join(filter(None, [profile.navigator_name, profile.navigator_last_name])) or role
    student_name = recipient_name
    if source.get("student"):
        student_name = frappe.db.get_value("Student", source.student, "full_name") or "Student"
    return recipient_name, profile.get(phone_field), student_name


def build_payload(row, source):
    recipient_name, phone, student_name = recipient_context(row, source)
    url = frappe.utils.get_url(f"/desk/{row.recipient_role.lower()}-dashboard")
    detail = row.detail or EVENTS[row.event][1]
    if row.event == "consent_request":
        from jcnp_management.api import validate_consent_token
        validate_consent_token(source.consent_token)
        url = frappe.utils.get_url() + "/parent-consent?token=" + source.consent_token
    elif row.event in ("student_account", "parent_account", "navigator_account", "account_setup"):
        url = frappe.utils.get_url("/jcnp-login")
        detail = f"{row.recipient_role} account access is ready. Use your existing password or Forgot Password."
    elif source.doctype == "Navigation Session":
        url += "#sessions" if row.recipient_role == "Student" or row.event in ("session_completed", "session_log_updated", "session_cancelled") else "#upcoming"
    elif row.event in ("mi_completed", "riasec_completed", "report_ready"):
        url += "#career-profile"
    return phone, [str(recipient_name), str(student_name), str(detail), url]


def _update(name, **values):
    frappe.db.set_value(LOG, name, values, update_modified=False)


def deliver(delivery):
    """Claim once before external I/O. Unknown outcomes require manual review."""
    rows = frappe.db.sql(f"select status from `tab{LOG}` where name=%s for update", (delivery,), as_dict=True)
    if not rows or rows[0].status != "Queued":
        frappe.db.rollback()
        return
    row = frappe.get_doc(LOG, delivery)
    settings = frappe.get_single("JCNP Settings")
    if not allowed(settings, row.event):
        _update(delivery, status="Skipped", error="Global or event switch is OFF")
        frappe.db.commit()
        return
    try:
        if settings.whatsapp_account != ACCOUNT or row.whatsapp_account != ACCOUNT:
            raise ValueError("JCNP WhatsApp account is required")
        if settings.get("wa_template_" + row.event) != row.template:
            raise ValueError("Template mapping changed; review this delivery")
        if frappe.db.get_value("WhatsApp Account", ACCOUNT, "status") != "Active":
            raise ValueError("WhatsApp account is inactive")
        validate_template(row.template, ACCOUNT)
        source = frappe.get_doc(row.reference_doctype, row.reference_name)
        if source.doctype == "Navigation Session" and row.event == "session_reminder" and (
            source.status not in ("Confirmed", "Scheduled") or frappe.utils.get_datetime(source.session_date) <= now_datetime()
        ):
            raise ValueError("Session is no longer eligible for this reminder")
        if row.event == "navigator_assignment" and source.assignment_status not in ("Assigned", "Active"):
            raise ValueError("Assignment is no longer active")
        phone, params = build_payload(row, source)
        phone = normalize_phone(phone, settings.whatsapp_country_code or "91")
        opted_in = {normalize_phone(p, settings.whatsapp_country_code or "91")
                    for p in (settings.whatsapp_opted_in_numbers or "").splitlines() if p.strip()}
        if not phone or phone not in opted_in:
            _update(delivery, status="Skipped", error="Missing phone or WhatsApp opt-in", phone_masked="***" + phone[-4:] if phone else "")
            frappe.db.commit()
            return
    except Exception:
        _update(delivery, status="Failed", error="Preflight failed: check template approval/mapping, account, reference and phone. No message sent.")
        frappe.db.commit()
        return
    _update(delivery, status="Sending", attempts=cint(row.attempts) + 1,
            last_attempt=now_datetime(), phone_masked="***" + phone[-4:], error="")
    frappe.db.commit()  # Persist claim before the plugin's before_insert performs network I/O.
    try:
        message = frappe.get_doc({
            "doctype": "WhatsApp Message", "type": "Outgoing", "message_type": "Template",
            "content_type": "text", "whatsapp_account": ACCOUNT, "template": row.template,
            "to": phone, "body_param": json.dumps({str(i): value for i, value in enumerate(params, 1)}),
            "reference_doctype": row.reference_doctype, "reference_name": row.reference_name,
        })
        message.insert(ignore_permissions=True)
        if not message.message_id:
            raise ValueError("No transport acknowledgement")
        _update(delivery, status="Accepted", whatsapp_message=message.name,
                meta_message_id=message.message_id, sent_on=now_datetime())
        frappe.db.commit()
    except Exception:
        frappe.db.rollback()
        _update(delivery, status="Unknown", error="Transport did not complete cleanly. Check WhatsApp Message/Meta before retrying; automatic resend disabled.")
        frappe.db.commit()


@frappe.whitelist()
def configuration():
    require_admin()
    templates = frappe.get_all("WhatsApp Templates", filters={"whatsapp_account": ACCOUNT},
                               fields=["name", "status", "language_code"])
    return {"account": ACCOUNT, "templates": templates,
            "events": [{"key": k, "label": v[1], "suggested_template": v[2]} for k, v in EVENTS.items()]}


@frappe.whitelist(methods=["POST"])
def retry(delivery):
    require_admin()
    frappe.db.sql(f"select name from `tab{LOG}` where name=%s for update", (delivery,))
    row = frappe.get_doc(LOG, delivery)
    # Only preflight failures/skips are safe to retry; never retry Accepted/Sending/Unknown.
    if row.status not in ("Failed", "Skipped"):
        frappe.throw("Only failed preflight or skipped deliveries can be retried safely")
    settings = frappe.get_single("JCNP Settings")
    if not allowed(settings, row.event):
        frappe.throw("Enable WhatsApp and this event first")
    if row.template != (settings.get("wa_template_" + row.event) or ""):
        frappe.throw("Restore the original template mapping before retrying this delivery")
    row.status = "Queued"
    row.save(ignore_permissions=True)
    frappe.db.after_commit.add(lambda: enqueue_delivery(row.name))
    return {"status": "Queued"}


def send_assignment(assignment_name):
    """Old queued job compatibility; no old credentials or direct transport."""
    from jcnp_management.services.communication_events import navigator_assignment
    navigator_assignment(frappe.get_doc("Navigator Assignment", assignment_name))


@frappe.whitelist(methods=["POST"])
def send_test(phone=None):
    require_admin()
    frappe.throw("Use JCNP Settings → Check WhatsApp Setup, then trigger the selected business event on a test record. The old direct test sender is retired.")
