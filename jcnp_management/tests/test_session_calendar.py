"""Session calendar contracts without site access or network calls."""
import unittest
from unittest.mock import patch

import frappe
from jcnp_management.services import session_calendar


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
