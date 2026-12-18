"""Import suppression and migration band regressions without live mutations."""

from contextlib import ExitStack
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

import frappe
from jcnp_management import migration
from jcnp_management.services import in_app_notifications as notices
from jcnp_management.services import whatsapp


class ImportSafetyTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(frappe, "flags", frappe._dict()))
        self.stack.enter_context(patch.object(frappe, "session", frappe._dict(user="actor@example.test")))
        self.db = MagicMock()
        self.stack.enter_context(patch.object(frappe, "db", self.db))
        self.stack.enter_context(patch.object(frappe, "generate_hash", return_value="test"))

    def test_desk_import_flags_stop_before_database_or_email_callback(self):
        for flag in ("in_import", "in_migrate", "jcnp_suppress_email"):
            with self.subTest(flag=flag), patch.object(frappe, "get_doc") as get_doc:
                frappe.flags.clear()
                frappe.flags[flag] = True
                self.db.reset_mock()
                notices.create_notification("user@example.test", event="test", subject="Test",
                    message="Test", reference_doctype="Student", reference_name="S",
                    link="/desk/student-dashboard")
                get_doc.assert_not_called()
                self.db.savepoint.assert_not_called()
                self.db.exists.assert_not_called()

    def test_desk_normal_notification_still_inserts(self):
        self.db.exists.side_effect = [True, False]
        self.db.get_value.return_value = 1
        with patch.object(frappe, "get_doc") as get_doc:
            notices.create_notification("user@example.test", event="test", subject="Test",
                message="Test", reference_doctype="Student", reference_name="S", link="/desk")
            get_doc.return_value.insert.assert_called_once()
            # Frappe's default header map does not contain the Alert type.
            from frappe.desk.doctype.notification_log.notification_log import get_email_header
            payload = frappe._dict(get_doc.call_args.args[0])
            self.assertEqual(get_email_header(payload), payload.email_header)
            self.assertTrue(payload.email_header)

    def test_whatsapp_import_flags_stop_before_settings_or_outbox(self):
        for flag in ("in_import", "in_migrate", "in_install", "jcnp_suppress_whatsapp"):
            with self.subTest(flag=flag), patch.object(frappe, "get_doc") as get_doc:
                frappe.flags.clear()
                frappe.flags[flag] = True
                self.db.reset_mock()
                whatsapp.queue_event("mi_completed", frappe._dict(doctype="MI Assessment", name="M"),
                    "Student", "S")
                get_doc.assert_not_called()
                self.db.get_single_value.assert_not_called()
                self.db.savepoint.assert_not_called()

    def test_nested_suppression_restores_flags_after_exception(self):
        frappe.flags.jcnp_suppress_email = "previous"
        frappe.flags.jcnp_suppress_whatsapp = False
        with self.assertRaises(ValueError):
            with whatsapp.suppress_notifications():
                with whatsapp.suppress_notifications():
                    self.assertTrue(frappe.flags.jcnp_suppress_whatsapp)
                self.assertTrue(frappe.flags.jcnp_suppress_email)
                raise ValueError("test")
        self.assertEqual(frappe.flags.jcnp_suppress_email, "previous")
        self.assertFalse(frappe.flags.jcnp_suppress_whatsapp)

    def test_mi_and_riasec_band_boundaries_match_submission(self):
        for assessment_type, domains in (("mi", migration.MI_DOMAINS), ("riasec", migration.RIASEC_DOMAINS)):
            for average, expected in ((1.99, "Emerging"), (2, "Moderate"), (2.49, "Moderate"),
                                      (2.99, "Moderate"), (3, "High"), (3.1, "High"), (4, "High")):
                with self.subTest(assessment_type=assessment_type, average=average):
                    self.db.exists.return_value = True
                    self.db.get_value.return_value = None
                    doc = SimpleNamespace(started_on=None, name="TEST", docstatus=0)
                    doc.set = lambda field, value: setattr(doc, field, value)
                    doc.insert = MagicMock()
                    row = {"student": "TEST-STUDENT", "assessment_type": assessment_type,
                           "completed_on": "2026-09-01 12:00:00",
                           "domains": {key: {"average": average} for key in domains}}
                    with patch.object(frappe, "new_doc", return_value=doc):
                        result = migration.run_assessment_result_import([row], generate_reports=0)
                    self.assertTrue(result["success"], result)
                    self.assertEqual(doc.profile_band, expected)
                    doc.insert.assert_called_once_with(ignore_permissions=True)


if __name__ == "__main__":
    unittest.main()
