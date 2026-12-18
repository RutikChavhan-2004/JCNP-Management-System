from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from jcnp_management.api import create_guardian_consent_token


class IntegrationTestInterestRegistration(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        self.previous_user = frappe.session.user
        frappe.set_user('Administrator')
        self.addCleanup(frappe.set_user, self.previous_user)
        # Test registration hooks without sending real emails.
        self.enterContext(patch('jcnp_management.api.send_parent_consent_email'))
        self.enterContext(patch('jcnp_management.api.send_student_interest_confirmation'))

    def registration(self, email=None):
        return frappe.get_doc({
            'doctype': 'Interest Registration',
            'first_name': 'Registration', 'last_name': 'Test',
            'email_id': email or f'{frappe.generate_hash(length=12)}@example.com',
            'class': '12', 'city': 'Akola', 'mobile_no': '9876543210',
            'parent_first_name': 'Parent', 'parent_last_name': 'Test',
            'parent_email_id': f'{frappe.generate_hash(length=12)}@example.com',
            'parent_mobile_no': '9876543211', 'status': 'Pending Consent',
        }).insert()

    def test_consent_link_and_repeated_creation(self):
        registration = self.registration()
        consents = frappe.get_all('Guardian Consent', filters={'interest_registration': registration.name}, pluck='name')
        self.assertEqual(len(consents), 1)
        consent = create_guardian_consent_token(registration)
        self.assertEqual(consent.name, consents[0])
        self.assertEqual(consent.interest_registration, registration.name)
        self.assertEqual(frappe.db.count('Guardian Consent', {'interest_registration': registration.name}), 1)

    def test_admin_can_manage_and_delete_registration_with_consent(self):
        registration = self.registration()
        consent = create_guardian_consent_token(registration)
        delivery = frappe.get_doc({
            'doctype': 'JCNP WhatsApp Delivery',
            'event': 'registration',
            'reference_doctype': registration.doctype,
            'reference_name': registration.name,
            'recipient_role': 'Student',
            'status': 'Skipped',
        }).insert(ignore_permissions=True)
        user = frappe.get_doc({
            'doctype': 'User', 'email': f'{frappe.generate_hash(length=12)}@example.com',
            'first_name': 'JCNP Admin Test', 'send_welcome_email': 0,
            'roles': [{'role': 'JCNP Admin'}],
        }).insert()
        frappe.set_user(user.name)
        for permission in ('read', 'create', 'write', 'delete'):
            self.assertTrue(frappe.has_permission('Interest Registration', permission))
        frappe.delete_doc('Interest Registration', registration.name)
        self.assertFalse(frappe.db.exists('Interest Registration', registration.name))
        self.assertFalse(frappe.db.exists('Guardian Consent', consent.name))
        self.assertTrue(frappe.db.exists('JCNP WhatsApp Delivery', delivery.name))

    def test_linked_consent_cannot_be_forcibly_deleted(self):
        registration = self.registration()
        consent = create_guardian_consent_token(registration)
        other = self.registration()
        other_consent = create_guardian_consent_token(other)
        # An incoming link must retain Frappe's normal protection.
        other_consent.db_set('amended_from', consent.name)
        with self.assertRaises(frappe.LinkExistsError):
            frappe.delete_doc('Interest Registration', registration.name)
        self.assertTrue(frappe.db.exists('Interest Registration', registration.name))
        self.assertTrue(frappe.db.exists('Guardian Consent', consent.name))

    def test_pending_duplicates_blocked_received_allowed(self):
        for status in ('Pending Consent', 'Consent Sent', 'Consent Received'):
            with self.subTest(status=status):
                registration = self.registration()
                registration.db_set('status', status)
                if status == 'Consent Received':
                    second = self.registration(registration.email_id)
                    self.assertNotEqual(second.name, registration.name)
                    self.assertEqual(create_guardian_consent_token(second).interest_registration, second.name)
                else:
                    with self.assertRaisesRegex(frappe.ValidationError, 'already awaiting parent consent'):
                        self.registration(registration.email_id)
