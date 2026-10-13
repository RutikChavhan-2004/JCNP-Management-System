"""Temporarily mute JCNP notifications without requiring transport integrations."""
from contextlib import contextmanager

import frappe


@contextmanager
def suppress_notifications():
    keys = ('jcnp_suppress_email', 'jcnp_suppress_whatsapp')
    previous = {key: frappe.flags.get(key) for key in keys}
    for key in keys:
        frappe.flags[key] = True
    try:
        yield
    finally:
        for key, value in previous.items():
            frappe.flags[key] = value
