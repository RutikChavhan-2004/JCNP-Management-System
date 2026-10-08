"""Authentication routing contracts; no database mutations or outbound email."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
from werkzeug.wrappers import Response
from jcnp_management import portal_auth as auth


class PortalAuthTests(unittest.TestCase):
    def test_login_hook_uses_authenticated_user_before_session_creation(self):
        from jcnp_management.api import jcnp_login_redirect

        cache = Mock()
        for role, route in auth.PORTALS:
            cache.reset_mock()
            with self.subTest(role=role), \
                 patch.object(auth.frappe, 'session', auth.frappe._dict(user='Guest')), \
                 patch.object(auth.frappe, 'get_roles', return_value=[role]) as roles, \
                 patch.object(auth.frappe, 'cache', cache):
                jcnp_login_redirect(SimpleNamespace(user='portal@example.test'))
                roles.assert_called_once_with('portal@example.test')
                cache.hset.assert_called_once_with('redirect_after_login', 'portal@example.test', route)

    def test_frappe_login_response_keeps_session_cookie_and_dashboard_route(self):
        from frappe.auth import CookieManager, LoginManager

        for user_type, message in [('System User', 'Logged In'), ('Website User', 'No App')]:
            with self.subTest(user_type=user_type):
                response = {}
                cookies = CookieManager()
                session = auth.frappe._dict(user='portal@example.test', sid='synthetic-session')
                request = SimpleNamespace(scheme='https', cookies={})
                local = SimpleNamespace(response=response, session=session, cookie_manager=cookies,
                                        request=request, lang='en')
                manager = LoginManager.__new__(LoginManager)
                manager.user = session.user
                manager.info = auth.frappe._dict(user_type=user_type, first_name='Portal', last_name='Test')
                cache = Mock()
                cache.hget.return_value = '/desk/student-dashboard'
                with patch.object(auth.frappe, 'local', local), \
                     patch.object(auth.frappe, 'session', session), \
                     patch.object(auth.frappe, 'response', response), \
                     patch.object(auth.frappe, 'cache', cache), \
                     patch('frappe.auth.get_expiry_in_seconds', return_value=3600), \
                     patch('frappe.auth.get_home_page', return_value='desk'), \
                     patch('frappe.auth.get_default_path', return_value='/'):
                    manager.set_user_info()
                    wrapped = Response(auth.frappe.as_json(response), mimetype='application/json')
                    with patch.object(auth.frappe, 'get_roles', return_value=['JCNP Student']):
                        auth.after_request(wrapped, request)
                self.assertEqual(wrapped.get_json()['message'], message)
                self.assertEqual(wrapped.get_json()['home_page'], '/desk/student-dashboard')
                self.assertEqual(wrapped.get_json()['redirect_to'], '/desk/student-dashboard')
                self.assertEqual(cookies.cookies['sid']['value'], 'synthetic-session')
                self.assertTrue(cookies.cookies['sid']['httponly'])
                self.assertTrue(cookies.cookies['sid']['secure'])
                cache.hdel.assert_called_once_with('redirect_after_login', session.user)

    def test_redirect_api_uses_the_current_session_roles(self):
        from jcnp_management.api import get_jcnp_user_redirect

        cases = [(role, route) for role, route in auth.PORTALS]
        cases += [(role, '/desk/admin-dashboard') for role in auth.INTERNAL_ROLES]
        for role, route in cases:
            with self.subTest(role=role), \
                 patch.object(auth.frappe, 'session', auth.frappe._dict(user='portal@example.test')), \
                 patch.object(auth.frappe, 'get_roles', return_value=[role]) as roles:
                self.assertEqual(get_jcnp_user_redirect(), {'route': route})
                roles.assert_called_with('portal@example.test')

    def test_redirect_api_guest_and_unconfigured_accounts_are_not_granted_portal_access(self):
        from jcnp_management.api import get_jcnp_user_redirect

        with patch.object(auth.frappe, 'session', auth.frappe._dict(user='Guest')), \
             patch.object(auth.frappe, 'get_roles') as roles:
            self.assertEqual(get_jcnp_user_redirect(), {'route': '/jcnp-login'})
            roles.assert_not_called()
        for user_type, expected in [('Website User', '/jcnp-login'), ('System User', '/desk')]:
            with self.subTest(user_type=user_type), \
                 patch.object(auth.frappe, 'session', auth.frappe._dict(user='other@example.test')), \
                 patch.object(auth.frappe, 'get_roles', return_value=['All']), \
                 patch.object(auth.frappe, 'get_cached_value', return_value=user_type):
                self.assertEqual(get_jcnp_user_redirect(), {'route': expected})

    def test_redirect_api_internal_roles_override_portal_roles(self):
        from jcnp_management.api import get_jcnp_user_redirect

        with patch.object(auth.frappe, 'session', auth.frappe._dict(user='admin@example.test')), \
             patch.object(auth.frappe, 'get_roles', return_value=['JCNP Student', 'JCNP Admin']):
            self.assertEqual(get_jcnp_user_redirect(), {'route': '/desk/admin-dashboard'})
        with patch.object(auth.frappe, 'session', auth.frappe._dict(user='Administrator')):
            self.assertEqual(get_jcnp_user_redirect(), {'route': '/desk/admin-dashboard'})

    def test_failed_login_response_is_not_rewritten_as_success(self):
        for payload in ({'message': 'Invalid login credentials'}, {'verification': {'method': 'OTP App'}},
                        {'message': 'Password Reset', 'redirect_to': '/update-password?key=test'}):
            response = Response(auth.frappe.as_json(payload), mimetype='application/json')
            original = response.get_data()
            with patch.object(auth, 'portal_route', return_value='/desk/student-dashboard'):
                auth.after_request(response, None)
            self.assertEqual(response.get_data(), original)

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
