"""JCNP Desk notification contracts without email, WhatsApp, or live mutations."""

from contextlib import ExitStack
import unittest
from unittest.mock import MagicMock, patch

import frappe

from jcnp_management import api
from jcnp_management.services import in_app_notifications as notices


class NotificationServiceTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.db = MagicMock()
        self.stack.enter_context(patch.object(frappe, "db", self.db))
        self.stack.enter_context(patch.object(frappe, "flags", frappe._dict()))
        self.stack.enter_context(patch.object(frappe, "generate_hash", return_value="savepoint"))
        self.stack.enter_context(patch.object(frappe, "log_error"))
        self.stack.enter_context(patch.object(frappe, "session", frappe._dict(user="actor@example.com")))

    def tearDown(self):
        self.stack.close()

    def test_notification_is_idempotent_and_has_reference_sender_and_link(self):
        inserted = set()

        def exists(doctype, name):
            if doctype == "User":
                return True
            return name in inserted

        def get_doc(payload):
            inserted.add(payload["name"])
            return MagicMock()

        self.db.exists.side_effect = exists
        self.db.get_value.return_value = 1
        with patch.object(frappe, "get_doc", side_effect=get_doc) as make_doc:
            values = dict(
                event="test_event", subject="Subject", message="Message",
                reference_doctype="Student", reference_name="S1",
                link="/app/student/S1",
            )
            first = notices.create_notification("student@example.com", **values)
            second = notices.create_notification("student@example.com", **values)

        self.assertEqual(first, second)
        self.assertEqual(make_doc.call_count, 1)
        payload = make_doc.call_args.args[0]
        self.assertEqual(payload["for_user"], "student@example.com")
        self.assertEqual(payload["from_user"], "actor@example.com")
        self.assertEqual(payload["document_type"], "Student")
        self.assertEqual(payload["document_name"], "S1")
        self.assertEqual(payload["link"], "/app/student/S1")

    def test_notification_failure_isolated_and_rolled_back(self):
        self.db.exists.side_effect = RuntimeError("private failure")
        result = notices.create_notification(
            "student@example.com", event="event", subject="Subject", message="Message",
            reference_doctype="Student", reference_name="S1", link="/app/student/S1",
        )
        self.assertIsNone(result)
        self.db.rollback.assert_called_once_with(save_point="jcnp_notice_savepoint")
        self.assertNotIn("private failure", str(frappe.log_error.call_args))

    def test_event_notification_failure_does_not_escape_to_business_caller(self):
        registration = frappe._dict(name="IR1", first_name="Student", last_name="Name")
        with patch.object(notices, "admin_users", return_value=["admin@example.com"]), \
             patch.object(notices, "notify_users", side_effect=RuntimeError("notification failed")):
            result = notices.interest_registration(registration, frappe._dict(name="GC1"))
        self.assertIsNone(result)
        self.assertNotIn("notification failed", str(frappe.log_error.call_args))

    def test_interest_registration_and_consent_request_notify_only_admins(self):
        registration = frappe._dict(
            name="IR1", first_name="Student", last_name="Name"
        )
        consent = frappe._dict(name="GC1")
        with patch.object(notices, "admin_users", return_value=["admin@example.com"]), \
             patch.object(notices, "notify_users") as notify:
            notices.interest_registration(registration, consent)

        self.assertEqual([call.kwargs["event"] for call in notify.call_args_list], [
            "interest_registration_submitted", "guardian_consent_requested",
        ])
        self.assertEqual(notify.call_args_list[0].args[0], [
            ("admin@example.com", "/app/interest-registration/IR1")
        ])
        self.assertNotIn("token", str(notify.call_args_list).lower())

    def test_consent_and_student_parent_onboarding_recipients(self):
        consent = frappe._dict(name="GC1")
        student = frappe._dict(name="S1", full_name="Student Name", user="student@example.com")
        parent = frappe._dict(name="P1", user="parent@example.com")
        with patch.object(notices, "admin_users", return_value=["admin@example.com"]), \
             patch.object(notices, "notify_users") as notify:
            notices.guardian_consent_approved(consent, student, parent, True, True)

        self.assertEqual([call.kwargs["event"] for call in notify.call_args_list], [
            "guardian_consent_approved", "student_onboarding_created", "parent_onboarding_created",
        ])
        approval_users = {user for user, _link in notify.call_args_list[0].args[0]}
        self.assertEqual(approval_users, {
            "admin@example.com", "student@example.com", "parent@example.com",
        })
        self.assertEqual({user for user, _link in notify.call_args_list[1].args[0]}, {
            "admin@example.com", "student@example.com",
        })
        self.assertEqual({user for user, _link in notify.call_args_list[2].args[0]}, {
            "admin@example.com", "parent@example.com",
        })

    def test_navigator_activation_and_assignment_recipients(self):
        profile = frappe._dict(
            name="N1", navigator_name="Nav", navigator_last_name="Name",
            user="navigator@example.com",
        )
        student = frappe._dict(
            name="S1", full_name="Student Name", user="student@example.com",
            parent_profile="P1",
        )
        assignment = frappe._dict(name="A1", student="S1", navigator_profile="N1")
        with patch.object(notices, "admin_users", return_value=["admin@example.com"]), \
             patch.object(notices, "notify_users") as notify:
            notices.navigator_activated(profile)
            with patch.object(frappe, "get_doc", side_effect=[student, profile]):
                self.db.get_value.return_value = "parent@example.com"
                notices.navigator_assigned(assignment)

        activation_users = {user for user, _link in notify.call_args_list[0].args[0]}
        assignment_users = {user for user, _link in notify.call_args_list[1].args[0]}
        self.assertEqual(activation_users, {"admin@example.com", "navigator@example.com"})
        self.assertEqual(assignment_users, {
            "admin@example.com", "student@example.com", "parent@example.com",
            "navigator@example.com",
        })

    def test_assessments_and_report_notify_student_and_admins(self):
        student = frappe._dict(name="S1", full_name="Student Name", user="student@example.com")
        with patch.object(notices, "admin_users", return_value=["admin@example.com"]), \
             patch.object(notices, "notify_users") as notify, \
             patch.object(frappe, "get_doc", return_value=student):
            for doctype in ("MI Assessment", "RIASEC Assessment"):
                assessment = MagicMock(
                    doctype=doctype, name=doctype[:2], student="S1", assessment_status="Completed"
                )
                assessment.get_doc_before_save.return_value = None
                notices.assessment_completed(assessment)
            notices.career_report_ready(frappe._dict(
                name="CR1", student="S1", report_status="Generated",
                report_pdf="/private/files/report.pdf", report_version="1",
            ))

        self.assertEqual([call.kwargs["event"] for call in notify.call_args_list], [
            "mi_assessment_completed", "riasec_assessment_completed", "career_report_ready",
        ])
        for call in notify.call_args_list:
            self.assertEqual({user for user, _link in call.args[0]}, {
                "admin@example.com", "student@example.com",
            })


class ExistingSessionNotificationTests(unittest.TestCase):
    def setUp(self):
        self.student = frappe._dict(
            full_name="Student Name", user="student@example.com", email="student@example.com"
        )
        self.navigator = frappe._dict(
            full_name="Navigator Name", user="navigator@example.com", email="navigator@example.com"
        )
        self.session = MagicMock(
            name="SESSION1", student="S1", navigator="N1", session_mode="Online",
            session_date="2026-10-01 10:00:00", status="Confirmed",
        )

    def test_all_existing_session_event_branches_keep_intended_recipients(self):
        cases = [
            ("proposed_by_student", "Confirmed", ["navigator@example.com"]),
            ("proposed_by_navigator", "Confirmed", ["student@example.com"]),
            ("student_response", "Confirmed", ["navigator@example.com"]),
            ("navigator_response", "Cancelled", ["student@example.com"]),
            ("navigator_status", "Completed", ["student@example.com"]),
            ("navigator_log_updated", "Completed", ["student@example.com"]),
            ("student_log_updated", "Completed", ["navigator@example.com"]),
            ("admin_log_updated", "Completed", ["student@example.com", "navigator@example.com"]),
            ("admin_cancelled", "Cancelled", ["student@example.com", "navigator@example.com"]),
            ("rescheduled", "Proposed", ["student@example.com", "navigator@example.com"]),
        ]
        with patch.object(api.whatsapp_events, "session_event"), \
             patch.object(api, "_session_party_details", return_value=(self.student, self.navigator)), \
             patch.object(api, "_create_session_notification") as create, \
             patch.object(api, "_send_session_email"), \
             patch.object(api, "_notify_session_admins"):
            for event, status, expected in cases:
                with self.subTest(event=event, status=status):
                    create.reset_mock()
                    self.session.status = status
                    api._notify_session_event(self.session, event)
                    self.assertEqual([call.args[0] for call in create.call_args_list], expected)

    def test_existing_session_reminder_notifies_both_parties_and_admins(self):
        with patch.object(api.whatsapp_events, "session_reminder"), \
             patch.object(api, "_session_party_details", return_value=(self.student, self.navigator)), \
             patch.object(api, "_create_session_notification") as create, \
             patch.object(api, "_send_session_email"), \
             patch.object(api, "_notify_session_admins") as admins:
            api._send_session_reminder(self.session, "in 24 hours")
        self.assertEqual([call.args[0] for call in create.call_args_list], [
            "student@example.com", "navigator@example.com",
        ])
        admins.assert_called_once()

    def test_session_notification_uses_common_service(self):
        with patch.object(api.desk_notifications, "session_notification") as notify:
            api._create_session_notification("student@example.com", self.session, "Subject", "Message")
        notify.assert_called_once_with(
            "student@example.com", self.session, "Subject", "Message"
        )


if __name__ == "__main__":
    unittest.main()
