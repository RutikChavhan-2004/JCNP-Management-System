"""Authentication routing contracts; no database mutations or outbound email."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
from werkzeug.wrappers import Response
from jcnp_management import portal_auth as auth


class PortalAuthTests(unittest.TestCase):
    def test_role_routes_and_internal_precedence(self):
        for role, expected in auth.PORTALS:
            with self.subTest(role=role), patch.object(auth.frappe, 'get_roles', return_value=[role]):
                self.assertEqual(auth.portal_route('portal@example.test'), expected)
        for roles in (['System Manager', 'JCNP Student'], ['JCNP Admin'], ['Employee']):
            with patch.object(auth.frappe, 'get_roles', return_value=roles):
                self.assertIsNone(auth.portal_route('internal@example.test'))
        self.assertIsNone(auth.portal_route('Administrator'))
        self.assertIsNone(auth.portal_route('Guest'))

    def test_login_response_routes_both_user_types(self):
        for message in ('Logged In', 'No App'):
            response = Response(auth.frappe.as_json({'message': message, 'home_page': '/desk'}), mimetype='application/json')
            with patch.object(auth, 'portal_route', return_value='/desk/student-dashboard'):
                auth.after_request(response, None)
            self.assertEqual(response.get_json()['home_page'], '/desk/student-dashboard')
            self.assertEqual(response.get_json()['redirect_to'], '/desk/student-dashboard')

    def test_internal_response_unchanged(self):
        response = Response('{"message":"Logged In","home_page":"/desk"}', mimetype='application/json')
        original = response.get_data()
        with patch.object(auth, 'portal_route', return_value=None):
            auth.after_request(response, None)
        self.assertEqual(response.get_data(), original)

    def test_reset_logs_out_portal_user_and_returns_login(self):
        local = SimpleNamespace(response={}, login_manager=Mock())
        with patch.object(auth.frappe, 'local', local), patch.object(auth, 'portal_route', return_value='/parent-dashboard'), patch('frappe.core.doctype.user.user.update_password', return_value='/desk'):
            self.assertEqual(auth.update_password('password', key='reset-key'), '/jcnp-login')
            local.login_manager.logout.assert_called_once()

    def test_invalid_key_and_internal_reset_preserved(self):
        for code, route, expected in [(410, '/desk/student-dashboard', 'Invalid Link'), (200, None, '/desk')]:
            local = SimpleNamespace(response={'http_status_code': code}, login_manager=Mock())
            with patch.object(auth.frappe, 'local', local), patch.object(auth, 'portal_route', return_value=route), patch('frappe.core.doctype.user.user.update_password', return_value=expected):
                self.assertEqual(auth.update_password('password', key='key'), expected)
                local.login_manager.logout.assert_not_called()

    def test_desk_aliases_and_login_redirect_to_portal(self):
        for path in ('/desk', '/desk/student/TEST', '/app/student', '/login', '/jcnp-login'):
            with self.subTest(path=path), patch.object(auth.frappe, 'request', SimpleNamespace(path=path)), patch.object(auth, 'portal_route', return_value='/desk/student-dashboard'):
                with self.assertRaises(auth.PortalRedirect) as redirect:
                    auth.before_request()
                self.assertEqual(redirect.exception.new_url, '/desk/student-dashboard')
                self.assertEqual(redirect.exception.code, 302)

    def test_student_frappe_pages_do_not_redirect_in_a_loop(self):
        for prefix in ('desk', 'app'):
            for page in ('student-dashboard', 'student-mi-assessment', 'student-riasec-assessment'):
                with patch.object(auth.frappe, 'request', SimpleNamespace(path=f'/{prefix}/{page}')), patch.object(auth, 'portal_route', return_value='/desk/student-dashboard'):
                    auth.before_request()

    def test_student_website_aliases_restore_frappe_pages(self):
        for path, expected in (('/student-dashboard', '/desk/student-dashboard'), ('/mi-assessment', '/desk/student-mi-assessment'), ('/riasec-assessment', '/desk/student-riasec-assessment')):
            with patch.object(auth.frappe, 'request', SimpleNamespace(path=path)), patch.object(auth, 'portal_route', return_value='/desk/student-dashboard'):
                with self.assertRaises(auth.PortalRedirect) as redirect:
                    auth.before_request()
                self.assertEqual(redirect.exception.new_url, expected)

    def test_parent_and_navigator_use_frappe_dashboard(self):
        for role, page in (('JCNP Parent', 'parent-dashboard'), ('JCNP Navigator', 'navigator-dashboard')):
            route = '/desk/' + page
            with patch.object(auth.frappe, 'get_roles', return_value=[role]):
                self.assertEqual(auth.portal_route('portal@example.test'), route)
            for path in (route, '/app/' + page):
                with patch.object(auth.frappe, 'request', SimpleNamespace(path=path)), patch.object(auth, 'portal_route', return_value=route):
                    auth.before_request()
            for path in ('/' + page, '/desk', '/login', '/jcnp-login', '/desk/admin-dashboard'):
                with patch.object(auth.frappe, 'request', SimpleNamespace(path=path)), patch.object(auth, 'portal_route', return_value=route):
                    with self.assertRaises(auth.PortalRedirect) as redirect:
                        auth.before_request()
                    self.assertEqual(redirect.exception.new_url, route)

    def test_internal_desk_is_not_redirected(self):
        with patch.object(auth.frappe, 'request', SimpleNamespace(path='/desk')), patch.object(auth, 'portal_route', return_value=None):
            auth.before_request()

    def test_all_portals_can_open_and_reload_session_calendar(self):
        for role, route in auth.PORTALS:
            for prefix in ('desk', 'app'):
                for suffix in ('', '/default', '/default/'):
                    path = f'/{prefix}/navigation-session/view/calendar{suffix}'
                    with self.subTest(role=role, path=path), \
                         patch.object(auth.frappe, 'request', SimpleNamespace(path=path)), \
                         patch.object(auth, 'portal_route', return_value=route):
                        auth.before_request()

    def test_calendar_exception_does_not_open_unrelated_desk_routes(self):
        for role, route in auth.PORTALS:
            for path in ('/desk/user', '/desk/admin-dashboard',
                         '/desk/navigation-session/view/calendar-fake',
                         '/desk/navigation-session/view/calendar/default/extra'):
                with self.subTest(role=role, path=path), \
                     patch.object(auth.frappe, 'request', SimpleNamespace(path=path)), \
                     patch.object(auth, 'portal_route', return_value=route):
                    with self.assertRaises(auth.PortalRedirect):
                        auth.before_request()

    def test_legacy_login_alias_uses_jcnp_login(self):
        with patch.object(auth.frappe, 'request', SimpleNamespace(path='/portal-login')):
            with self.assertRaises(auth.PortalRedirect) as redirect:
                auth.before_request()
            self.assertEqual(redirect.exception.new_url, '/jcnp-login')

    def test_guest_can_open_custom_login(self):
        with patch.object(auth.frappe, 'request', SimpleNamespace(path='/jcnp-login')), patch.object(auth, 'portal_route', return_value=None):
            auth.before_request()

    def test_authenticated_password_change_preserved(self):
        with patch('frappe.core.doctype.user.user.update_password', return_value='/desk'):
            self.assertEqual(auth.update_password('password', old_password='old'), '/desk')

if __name__ == '__main__':
    unittest.main()
