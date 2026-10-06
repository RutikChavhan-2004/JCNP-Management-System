"""Calendar data uses the same permission query as the session list."""

from datetime import datetime, timedelta

import frappe
from frappe.utils import get_datetime, get_time


def calendar_event(session):
    start = get_datetime(session.session_date)
    if session.start_time:
        start = datetime.combine(start.date(), get_time(session.start_time))
    end = start + timedelta(hours=1)
    if session.end_time:
        end = datetime.combine(start.date(), get_time(session.end_time))
        if end <= start:
            end += timedelta(days=1)
    return {
        "name": session.name, "starts_on": str(start), "ends_on": str(end),
        "title": f"{session.student} · {session.session_mode} · {session.status}",
        "status": session.status, "all_day": 0, "can_edit": False,
    }


@frappe.whitelist()
def get_events(start, end, filters=None, **kwargs):
    start, end = get_datetime(start), get_datetime(end)
    if end <= start or (end - start).days > 370:
        frappe.throw("Please select a calendar range of up to one year")
    filters = frappe.parse_json(filters) if filters else []
    if isinstance(filters, dict):
        filters = [[key, *(value if isinstance(value, list) else ["=", value])]
                   for key, value in filters.items()]
    filters = list(filters)
    filters.extend([
        ["session_date", ">=", (start - timedelta(days=1)).date()],
        ["session_date", "<", end + timedelta(days=1)],
    ])
    # Always use get_list: student, parent and navigator permission hooks must apply.
    sessions = frappe.get_list(
        "Navigation Session",
        fields=["name", "student", "session_date", "start_time", "end_time", "session_mode", "status"],
        filters=filters,
        limit_page_length=0,
    )
    return [event for session in sessions
            if get_datetime((event := calendar_event(session))["starts_on"]) < end
            and get_datetime(event["ends_on"]) > start]
