"""Dry-run-first utilities for migrating JCNP users and assessment results.

These functions are intentionally separate from request APIs so one-off imports can
be queued with ``bench execute`` and safely retried.
"""

import json

import frappe
from frappe.utils import cint, get_datetime, now_datetime


MI_DOMAINS = {
    "linguistic": "Linguistic",
    "logical_mathematical": "Logical-Mathematical",
    "spatial": "Spatial",
    "bodily_kinesthetic": "Bodily-Kinesthetic",
    "musical": "Musical",
    "interpersonal": "Interpersonal",
    "intrapersonal": "Intrapersonal",
    "naturalistic": "Naturalistic",
}
RIASEC_DOMAINS = {
    "realistic": "Realistic",
    "investigative": "Investigative",
    "artistic": "Artistic",
    "social": "Social",
    "enterprising": "Enterprising",
    "conventional": "Conventional",
}
RIASEC_CODES = {
    "realistic": "R", "investigative": "I", "artistic": "A",
    "social": "S", "enterprising": "E", "conventional": "C",
}
PROFILE_TYPES = {
    "Student": ("Student", "full_name", "email", "user", "Student Welcome"),
    "Parent": ("Parent Profile", "first_name", "email", "user", "Parent Welcome"),
    "Navigator": ("Navigator Profile", "navigator_name", "email", "user", "Navigator Welcome"),
}
EXPECTED_ROLES = {"Student": "JCNP Student", "Parent": "JCNP Parent", "Navigator": "JCNP Navigator"}


def _require_admin():
    from jcnp_management.api import require_jcnp_admin

    require_jcnp_admin()


def _rows(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (TypeError, ValueError):
            frappe.throw("Rows must be a valid JSON array")
    if not isinstance(value, list):
        frappe.throw("Rows must be a JSON array")
    return value


def _student_id(value):
    value = str(value or "").strip()
    if not value:
        return None
    if frappe.db.exists("Student", value):
        return value
    return frappe.db.get_value("Student", {"email": value.lower()}, "name")


def _normalized_scores(row, domains):
    supplied = row.get("domains") or {}
    if isinstance(supplied, str):
        supplied = json.loads(supplied)
    scores = {}
    for key in domains:
        domain_value = supplied.get(key, supplied.get(domains[key], {}))
        if not isinstance(domain_value, dict):
            frappe.throw(f"{domains[key]} must contain an average and/or percentage object")
        average = domain_value.get("average", row.get(f"{key}_average"))
        percentage = domain_value.get("percentage", row.get(f"{key}_percentage"))
        if average in (None, "") and percentage in (None, ""):
            frappe.throw(f"{domains[key]} requires an average or percentage")
        if average in (None, "") and percentage not in (None, ""):
            average = float(percentage) / 25
        if percentage in (None, "") and average not in (None, ""):
            percentage = float(average) * 25
        average = float(average or 0)
        percentage = float(percentage or 0)
        if not 0 <= average <= 4 or not 0 <= percentage <= 100:
            frappe.throw(f"{domains[key]} score must be 0-4 and percentage 0-100")
        if abs((average * 25) - percentage) > 0.05:
            frappe.throw(f"{domains[key]} average and percentage do not match")
        scores[key] = {"average": round(average, 4), "percentage": round(percentage, 2)}
    if not any(item["average"] or item["percentage"] for item in scores.values()):
        frappe.throw("At least one domain score is required")
    return scores


def _validate_result_row(row, index):
    if not isinstance(row, dict):
        frappe.throw(f"Row {index}: each row must be an object")
    student = _student_id(row.get("student") or row.get("student_email"))
    if not student:
        frappe.throw(f"Row {index}: student name/email was not found")
    assessment_type = str(row.get("assessment_type") or row.get("type") or "").lower()
    if assessment_type not in ("mi", "riasec"):
        frappe.throw(f"Row {index}: assessment_type must be mi or riasec")
    domains = MI_DOMAINS if assessment_type == "mi" else RIASEC_DOMAINS
    return {
        "student": student,
        "assessment_type": assessment_type,
        "completed_on": get_datetime(row.get("completed_on") or now_datetime()),
        "scores": _normalized_scores(row, domains),
    }


def preview_assessment_result_import(rows):
    parsed = _rows(rows)
    valid, errors = [], []
    for index, row in enumerate(parsed, 1):
        try:
            valid.append(_validate_result_row(row, index))
        except Exception as exc:
            errors.append({"row": index, "error": str(exc)})
    return {"success": not errors, "total": len(parsed), "valid": valid, "errors": errors}


@frappe.whitelist()
def queue_assessment_result_import(rows, dry_run=1, overwrite=0, generate_reports=1):
    """Validate result rows now; queue mutations only after an explicit non-dry run."""

    _require_admin()
    preview = preview_assessment_result_import(rows)
    if cint(dry_run) or not preview["success"]:
        preview["dry_run"] = True
        return preview
    job = frappe.enqueue(
        "jcnp_management.migration.run_assessment_result_import",
        queue="long",
        rows=_rows(rows),
        overwrite=cint(overwrite),
        generate_reports=cint(generate_reports),
        job_name="JCNP assessment result migration",
    )
    return {"success": True, "queued": True, "job_id": job.id, "total": preview["total"]}


def run_assessment_result_import(rows, overwrite=0, generate_reports=1):
    """Background worker used by ``queue_assessment_result_import``."""

    imported, skipped, failed, affected_students = [], [], [], set()
    for index, raw_row in enumerate(_rows(rows), 1):
        try:
            row = _validate_result_row(raw_row, index)
            is_mi = row["assessment_type"] == "mi"
            doctype = "MI Assessment" if is_mi else "RIASEC Assessment"
            existing_name = frappe.db.get_value(
                doctype, {"student": row["student"]}, "name", order_by="creation desc"
            )
            if existing_name and not cint(overwrite):
                skipped.append({"row": index, "student": row["student"], "reason": "assessment already exists"})
                continue
            doc = frappe.get_doc(doctype, existing_name) if existing_name else frappe.new_doc(doctype)
            if existing_name and doc.docstatus:
                frappe.throw(f"Cannot overwrite submitted {doctype} {doc.name}")
            doc.student = row["student"]
            doc.assessment_status = "Completed"
            doc.started_on = doc.started_on or row["completed_on"]
            doc.completed_on = row["completed_on"]
            domains = MI_DOMAINS if is_mi else RIASEC_DOMAINS
            ranked = sorted(row["scores"], key=lambda key: row["scores"][key]["percentage"], reverse=True)
            for key in domains:
                doc.set(f"{key}_average", row["scores"][key]["average"])
                doc.set(f"{key}_percentage", row["scores"][key]["percentage"])
            if is_mi:
                doc.top_mi_domain = domains[ranked[0]]
            else:
                doc.top_riasec_domain = domains[ranked[0]]
                doc.second_riasec_domain = domains[ranked[1]]
                doc.third_riasec_domain = domains[ranked[2]]
                doc.holland_code = "".join(RIASEC_CODES[key] for key in ranked[:3])
            top_average = row["scores"][ranked[0]]["average"]
            doc.profile_band = "High" if top_average >= 3.25 else ("Moderate" if top_average >= 2.5 else "Emerging")
            doc.save(ignore_permissions=True) if existing_name else doc.insert(ignore_permissions=True)
            imported.append({"row": index, "student": row["student"], "assessment": doc.name})
            affected_students.add(row["student"])
            frappe.db.commit()
        except Exception as exc:
            frappe.db.rollback()
            failed.append({"row": index, "error": str(exc)})

    reports = []
    if cint(generate_reports):
        from jcnp_management.career_report_service import generate_and_attach_career_report

        for student in affected_students:
            try:
                report = generate_and_attach_career_report(student, force=bool(cint(overwrite)))
                if report:
                    reports.append({"student": student, "report": report.name})
                frappe.db.commit()
            except Exception as exc:
                frappe.db.rollback()
                failed.append({"student": student, "stage": "report", "error": str(exc)})
    return {"success": not failed, "imported": imported, "skipped": skipped, "failed": failed, "reports": reports}


def _report_candidates(student_emails=None, force=0):
    selected = {item.strip().lower() for item in str(student_emails or "").split(",") if item.strip()}
    candidates = []
    for student in frappe.get_all("Student", fields=["name", "email"]):
        email = (student.email or "").strip().lower()
        if selected and email not in selected and student.name.lower() not in selected:
            continue
        has_mi = bool(frappe.db.exists("MI Assessment", {"student": student.name, "assessment_status": "Completed"}))
        has_riasec = bool(frappe.db.exists("RIASEC Assessment", {"student": student.name, "assessment_status": "Completed"}))
        generated = bool(frappe.db.exists("Career Report", {"student": student.name, "report_status": "Generated"}))
        eligible = has_mi and has_riasec and (cint(force) or not generated)
        reason = ""
        if not has_mi or not has_riasec:
            reason = "both completed MI and RIASEC results are required"
        elif generated and not cint(force):
            reason = "report already generated"
        candidates.append({"student": student.name, "email": email, "eligible": eligible, "skip_reason": reason})
    return candidates


@frappe.whitelist()
def queue_career_report_generation(student_emails=None, dry_run=1, force=0):
    """Preview or queue reports after results were imported by another mechanism."""

    _require_admin()
    candidates = _report_candidates(student_emails, force)
    eligible = [item for item in candidates if item["eligible"]]
    if cint(dry_run):
        return {"success": True, "dry_run": True, "eligible": eligible,
                "skipped": [item for item in candidates if not item["eligible"]]}
    job = frappe.enqueue(
        "jcnp_management.migration.run_career_report_generation",
        queue="long",
        student_emails=student_emails,
        force=cint(force),
        job_name="JCNP migrated result report generation",
    )
    return {"success": True, "queued": True, "job_id": job.id, "eligible_count": len(eligible)}


def run_career_report_generation(student_emails=None, force=0):
    from jcnp_management.career_report_service import generate_and_attach_career_report

    generated, skipped, failed = [], [], []
    for candidate in _report_candidates(student_emails, force):
        if not candidate["eligible"]:
            skipped.append(candidate)
            continue
        try:
            report = generate_and_attach_career_report(candidate["student"], force=bool(cint(force)))
            frappe.db.commit()
            generated.append({"student": candidate["student"], "report": report.name})
        except Exception as exc:
            frappe.db.rollback()
            failed.append({"student": candidate["student"], "error": str(exc)})
    return {"success": not failed, "generated": generated, "skipped": skipped, "failed": failed}


def _credential_candidates(user_types, user_emails=None):
    requested = [item.strip().title() for item in str(user_types or "Student,Parent,Navigator").split(",") if item.strip()]
    selected_emails = {item.strip().lower() for item in str(user_emails or "").split(",") if item.strip()}
    invalid = [item for item in requested if item not in PROFILE_TYPES]
    if invalid:
        frappe.throw(f"Unsupported user types: {', '.join(invalid)}")
    candidates = []
    for user_type in requested:
        doctype, name_field, email_field, user_field, email_type = PROFILE_TYPES[user_type]
        for profile in frappe.get_all(doctype, fields=["name", name_field, email_field, user_field]):
            user = profile.get(user_field)
            email = (profile.get(email_field) or user or "").strip().lower()
            reference = f"migration-credentials:{user}"
            already_sent = bool(frappe.db.exists("JCNP Email Log", {"reference_id": reference, "status": "Sent"}))
            enabled = bool(user and frappe.db.get_value("User", user, "enabled"))
            has_role = bool(user and EXPECTED_ROLES[user_type] in frappe.get_roles(user))
            candidates.append({
                "user_type": user_type, "profile": profile.name, "user": user,
                "email": email, "first_name": profile.get(name_field),
                "email_type": email_type, "reference": reference,
                "eligible": bool(user and email and enabled and has_role and not already_sent),
                "skip_reason": "already sent" if already_sent else ("missing/disabled User" if not enabled else (f"missing {EXPECTED_ROLES[user_type]} role" if not has_role else "")),
            })
    user_counts = {}
    for candidate in candidates:
        if candidate["user"]:
            user_counts[candidate["user"]] = user_counts.get(candidate["user"], 0) + 1
    for candidate in candidates:
        if candidate["user"] and user_counts[candidate["user"]] > 1:
            candidate["eligible"] = False
            candidate["skip_reason"] = "User is linked to multiple portal profiles"
        elif selected_emails and candidate["email"] not in selected_emails:
            candidate["eligible"] = False
            candidate["skip_reason"] = "not in reviewed email batch"
    return candidates


@frappe.whitelist()
def queue_migrated_user_credentials(user_types="Student,Parent,Navigator", user_emails=None, dry_run=1):
    """Preview or queue one-time temporary credentials for migrated portal users."""

    _require_admin()
    if not cint(dry_run) and not str(user_emails or "").strip():
        frappe.throw("A reviewed comma-separated user_emails batch is required for credential delivery")
    candidates = _credential_candidates(user_types, user_emails)
    eligible = [item for item in candidates if item["eligible"]]
    if cint(dry_run):
        return {"success": True, "dry_run": True, "eligible": eligible, "skipped": [item for item in candidates if not item["eligible"]]}
    job = frappe.enqueue(
        "jcnp_management.migration.send_migrated_user_credentials",
        queue="short",
        user_types=user_types,
        user_emails=user_emails,
        job_name="JCNP migrated user credentials",
    )
    return {"success": True, "queued": True, "job_id": job.id, "eligible_count": len(eligible)}


def send_migrated_user_credentials(user_types="Student,Parent,Navigator", user_emails=None):
    """Rotate to a random temporary password, email it once, and retain no plaintext."""

    from jcnp_management.api import generate_jcnp_password, send_jcnp_login_credentials

    sent, skipped, failed = [], [], []
    if not str(user_emails or "").strip():
        frappe.throw("A reviewed comma-separated user_emails batch is required")
    for candidate in _credential_candidates(user_types, user_emails):
        if not candidate["eligible"]:
            skipped.append(candidate)
            continue
        log = frappe.get_doc({
            "doctype": "JCNP Email Log", "recipient_email": candidate["email"],
            "email_type": candidate["email_type"], "status": "Pending",
            "reference_id": candidate["reference"],
        })
        profile_field = {"Student": "student", "Parent": "parent_profile", "Navigator": "navigator_profile"}[candidate["user_type"]]
        log.set(profile_field, candidate["profile"])
        log.insert(ignore_permissions=True)
        frappe.db.commit()
        try:
            password = generate_jcnp_password()
            user_doc = frappe.get_doc("User", candidate["user"])
            user_doc.new_password = password
            user_doc.save(ignore_permissions=True)
            send_jcnp_login_credentials(candidate["email"], candidate["first_name"], password, candidate["user_type"])
            log.status = "Sent"
            log.sent_on = now_datetime()
            log.save(ignore_permissions=True)
            frappe.db.commit()
            sent.append({"user": candidate["user"], "profile": candidate["profile"]})
        except Exception as exc:
            frappe.db.rollback()
            frappe.db.set_value(
                "JCNP Email Log", log.name,
                {"status": "Failed", "error_message": str(exc)},
                update_modified=False,
            )
            frappe.db.commit()
            failed.append({"user": candidate["user"], "error": str(exc)})
    return {"success": not failed, "sent": sent, "skipped": skipped, "failed": failed}
