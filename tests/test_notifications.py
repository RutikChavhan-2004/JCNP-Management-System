"""No database or outgoing mail is needed for these service contract tests."""
import unittest
from unittest.mock import patch

from jcnp_management import api
from jcnp_management.services import notifications


class NotificationTests(unittest.TestCase):
    def test_legacy_imports_remain_available(self):
        for name in ('send_jcnp_login_credentials', 'send_parent_consent_email',
                     'send_student_interest_confirmation', 'render_jcnp_email_template',
                     'get_parent_consent_email_html', 'send_navigator_application_confirmation'):
            self.assertIs(getattr(api, name), getattr(notifications, name))

    def test_new_accounts_receive_credentials_for_each_portal(self):
        for role in ('Student', 'Parent', 'Navigator'):
            with self.subTest(role=role), \
                 patch.object(notifications.frappe.utils, 'get_url', return_value='https://example.test'), \
                 patch.object(notifications, 'render_jcnp_email_template', return_value=('Login', 'Body')) as render, \
                 patch.object(notifications.frappe, 'sendmail') as send:
                notifications.send_jcnp_login_credentials(' USER@EXAMPLE.COM ', 'Test', 'test-password', role)
                context = render.call_args.args[1]
                self.assertEqual(context['password'], 'test-password')
                self.assertEqual(context['account_type'], role)
                self.assertEqual(context['portal_url'], 'https://example.test/jcnp-login')
                send.assert_called_once_with(recipients=['user@example.com'], subject='Login', message='Body', now=True)

    def test_existing_account_gets_login_email_without_new_password(self):
        with patch.object(notifications.frappe.utils, 'get_url', return_value='https://example.test'), \
             patch.object(notifications.frappe, 'render_template', return_value='Existing account') as render, \
             patch.object(notifications.frappe, 'sendmail') as send:
            notifications.send_jcnp_login_credentials('parent@example.com', 'Parent', None, 'Parent')
            self.assertIn('existing password is unchanged', render.call_args.args[0])
            self.assertIsNone(render.call_args.args[1]['password'])
            self.assertEqual(send.call_args.kwargs['recipients'], ['parent@example.com'])

    def test_consent_link_and_recipient_are_preserved(self):
        with patch.object(notifications.frappe.utils, 'get_url', return_value='https://example.test'), \
             patch.object(notifications, 'render_jcnp_email_template', return_value=('Consent', 'Body')) as render, \
             patch.object(notifications.frappe, 'sendmail') as send:
            notifications.send_parent_consent_email(' Parent@Example.com ', 'Parent', 'Student', 'test-token')
            self.assertEqual(render.call_args.args[1]['consent_link'], 'https://example.test/parent-consent?token=test-token')
            self.assertEqual(send.call_args.kwargs['recipients'], ['parent@example.com'])


if __name__ == '__main__':
    unittest.main()
