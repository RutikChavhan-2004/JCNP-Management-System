"""Notification and calendar contracts without outgoing network calls."""
import unittest
from unittest.mock import MagicMock, patch

import frappe

from jcnp_management.services import assignment_notifications as assignments
from jcnp_management.services import session_calendar, whatsapp
from jcnp_management.jcnp_management.doctype.navigator_assignment.navigator_assignment import NavigatorAssignment


class AssignmentTests(unittest.TestCase):
    def test_creation_notifies_but_routine_edits_do_not(self):
        doc = MagicMock(assignment_status='Assigned', student='S1', navigator_profile='N1')
        doc.get_doc_before_save.return_value = None
        with patch.object(assignments, 'notify_assignment') as notify:
            NavigatorAssignment.on_update(doc)
            notify.assert_called_once_with(doc)
            notify.reset_mock()
            doc.get_doc_before_save.return_value = frappe._dict(
                assignment_status='Assigned', student='S1', navigator_profile='N1')
            NavigatorAssignment.on_update(doc)
            notify.assert_not_called()
            doc.navigator_profile = 'N2'
            NavigatorAssignment.on_update(doc)
            notify.assert_called_once()
            notify.reset_mock()
            doc.assignment_status = 'Cancelled'
            NavigatorAssignment.on_update(doc)
            notify.assert_not_called()

    def test_three_separate_queued_emails(self):
        contacts = [('Student', 'S', ' S@EXAMPLE.COM ', ''), ('Parent', 'P', 'p@example.com', ''),
                    ('Navigator', 'N', 'n@example.com', '')]
        with patch.object(assignments, 'ensure_templates'), \
             patch.object(assignments, 'assignment_contacts', return_value=(frappe._dict(full_name='S'), frappe._dict(navigator_name='N', email='n@example.com'), contacts)), \
             patch.object(assignments, 'render_jcnp_email_template', return_value=('Subject', 'Body')) as render, \
             patch.object(frappe.utils, 'get_url', side_effect=lambda path: 'https://test.local' + path), \
             patch.object(frappe, 'sendmail') as send, \
             patch.object(frappe, 'db', MagicMock(get_single_value=MagicMock(return_value=0))):
            assignments.notify_assignment(frappe._dict(name='A1'))
            self.assertEqual(send.call_count, 3)
            self.assertEqual(send.call_args_list[0].kwargs['recipients'], ['s@example.com'])
            self.assertTrue(all(c.kwargs['now'] is False for c in send.call_args_list))
            self.assertEqual([c.args[0] for c in render.call_args_list], [f'JCNP Navigator Assignment - {r}' for r in ('Student', 'Parent', 'Navigator')])


class CalendarTests(unittest.TestCase):
    def session(self, **changes):
        row = frappe._dict(name='S1', student='Student', session_date='2026-09-16 11:30:00',
                          start_time=None, end_time=None, session_mode='Online', status='Confirmed')
        row.update(changes)
        return row

    def test_default_duration_and_read_only(self):
        event = session_calendar.calendar_event(self.session())
        self.assertEqual(event['ends_on'], '2026-09-16 12:30:00')
        self.assertFalse(event['can_edit'])

    def test_explicit_times_and_overnight(self):
        event = session_calendar.calendar_event(self.session(start_time='23:30:00', end_time='00:30:00'))
        self.assertEqual(event['starts_on'], '2026-09-16 23:30:00')
        self.assertEqual(event['ends_on'], '2026-09-17 00:30:00')

    def test_permission_aware_query_and_range(self):
        with patch.object(frappe, 'get_list', return_value=[self.session(), self.session(session_date='2026-08-01 10:00:00')]) as query:
            events = session_calendar.get_events('2026-09-01', '2026-10-01')
            self.assertEqual(len(events), 1)
            self.assertEqual(query.call_args.args[0], 'Navigation Session')
            self.assertNotIn('ignore_permissions', query.call_args.kwargs)


class WhatsAppTests(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(whatsapp.normalize_phone('98765 43210'), '919876543210')
        self.assertEqual(whatsapp.normalize_phone('+44 7700 900123'), '447700900123')
        self.assertEqual(whatsapp.normalize_phone('00919876543210'), '919876543210')
        with self.assertRaises(ValueError):
            whatsapp.normalize_phone('invalid')

    def run_delivery(self, opted_in):
        settings = frappe._dict(whatsapp_enabled=1, whatsapp_navigator_assignment=1,
            whatsapp_account='JCNP WhatsApp', wa_template_navigator_assignment='T',
            whatsapp_country_code='91', whatsapp_opted_in_numbers=opted_in)
        row = frappe._dict(event='navigator_assignment', template='T', whatsapp_account='JCNP WhatsApp',
            reference_doctype='Navigator Assignment', reference_name='A', attempts=0)
        source = frappe._dict(doctype='Navigator Assignment', assignment_status='Active')
        message = MagicMock(message_id='wamid.test')
        message.name = 'MSG'
        db = MagicMock()
        db.sql.return_value = [frappe._dict(status='Queued')]
        db.get_value.return_value = 'Active'
        with patch.object(frappe, 'db', db), patch.object(frappe, 'get_single', return_value=settings), \
             patch.object(frappe, 'get_doc', side_effect=[row, source, message]) as get_doc, \
             patch.object(whatsapp, 'validate_template'), \
             patch.object(whatsapp, 'build_payload', return_value=('9876543210', ['Parent','Student','Navigator','https://test.local'])), \
             patch.object(whatsapp, 'now_datetime', return_value='2026-09-18 12:00:00'), \
             patch.object(whatsapp, '_update') as update:
            whatsapp.deliver('D')
            return message, get_doc, update

    def test_no_send_without_opt_in(self):
        message, get_doc, update = self.run_delivery('')
        message.insert.assert_not_called()
        self.assertEqual(update.call_args.kwargs['status'], 'Skipped')

    def test_plugin_transport_and_redacted_log(self):
        message, get_doc, update = self.run_delivery('+919876543210')
        message.insert.assert_called_once_with(ignore_permissions=True)
        payload = get_doc.call_args.args[0]
        self.assertEqual(payload['whatsapp_account'], 'JCNP WhatsApp')
        self.assertEqual(payload['doctype'], 'WhatsApp Message')
        self.assertEqual(update.call_args.kwargs['status'], 'Accepted')
        self.assertNotIn('919876543210', str(update.call_args_list))


if __name__ == '__main__':
    unittest.main()
