"""Run against a local site: bench env Python tests/run_portal_auth_flow.py SITE.

Creates isolated test users, captures outbound reset mail, and deletes only those
users in finally. Uses the real Frappe HTTP application and database.
"""
import os, re, uuid, sys
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from unittest.mock import patch
import frappe
SITES = str(Path(__file__).resolve().parents[3] / "sites")
os.chdir(SITES)
from frappe.app import application
from werkzeug.test import Client
from werkzeug.wrappers import Response

SITE = sys.argv[1] if len(sys.argv) > 1 else 's1.com'
os.chdir(SITES)
users = []

def connect():
    frappe.init(site=SITE, sites_path=SITES)
    frappe.connect()
    frappe.set_user('Administrator')

try:
    connect()
    frappe.clear_cache()
    for role in ('JCNP Student', 'JCNP Parent', 'JCNP Navigator', 'System Manager'):
        email = 'auth-flow-' + uuid.uuid4().hex[:12] + '@example.test'
        doc = frappe.get_doc(dict(doctype='User', email=email, first_name='Auth Flow Test', enabled=1, user_type='System User', send_welcome_email=0, roles=[{'role': role}]))
        doc.insert(ignore_permissions=True)
        users.append((email,role))
    frappe.db.commit()
    frappe.destroy()
    for email,role in users:
        client = Client(application, Response)
        ip = '192.0.2.' + str(1 + int(uuid.uuid4().hex[:4], 16) % 250)
        def get(path): return client.get(path, base_url='http://' + SITE, environ_overrides={'REMOTE_ADDR': ip})
        def post(path,data): return client.post(path, data=data, base_url='http://' + SITE, environ_overrides={'REMOTE_ADDR': ip})
        response = get('/jcnp-login')
        assert response.status_code == 200, ('login GET', response.status_code)
        assert 'id="jcnp-login-form"' in response.get_data(as_text=True), 'Custom login form missing'
        with patch('frappe.sendmail') as mail:
            response = post('/api/method/frappe.core.doctype.user.user.reset_password', {'user':email})
            assert response.status_code == 200, ('forgot', response.status_code, response.get_data(as_text=True)[:400])
            assert mail.called, 'No reset email generated'
            content = str(mail.call_args)
            match = re.search(r'(?:https?://[^\s\'"<>]+)?/update-password\?key=([A-Za-z0-9_-]+)',content)
            assert match, 'Missing reset email link'
            key = match.group(1)
        response = get('/update-password?key='+key)
        assert response.status_code == 200, ('reset page',response.status_code)
        password = 'NewAuth!' + uuid.uuid4().hex
        response = post('/api/method/frappe.core.doctype.user.user.update_password', {'key':key, 'new_password':password})
        assert response.status_code == 200, ('change',response.status_code,response.get_data(as_text=True)[:500])
        route = response.get_json()['message']
        if role == 'System Manager':
            assert route.startswith(('/desk','/apps')), route
            assert get('/desk').status_code == 200, 'Internal Desk blocked'
            print(role+': reset retains internal destination '+route+'; Desk access: PASS')
            continue
        assert route == '/jcnp-login', route
        replay = post('/api/method/frappe.core.doctype.user.user.update_password', {'key':key, 'new_password':password})
        assert replay.status_code == 410, 'Reset key must be single-use'
        assert get('/jcnp-login').status_code == 200, 'reset left user logged in'
        response = post('/api/method/login', {'usr':email,'pwd':password})
        assert response.status_code == 200, ('login',response.status_code)
        expected = {'JCNP Student':'/desk/student-dashboard','JCNP Parent':'/desk/parent-dashboard','JCNP Navigator':'/desk/navigator-dashboard'}[role]
        assert response.get_json()['home_page'] == expected, response.get_json()
        response = get(expected)
        assert response.status_code == 200, ('portal',expected,response.status_code,response.get_data(as_text=True)[-600:])
        alias = get(expected.removeprefix('/desk'))
        assert alias.status_code == 302 and alias.headers['Location'].endswith(expected)
        if role == 'JCNP Student':
            alias = get('/student-dashboard')
            assert alias.status_code == 302 and alias.headers['Location'].endswith(expected)
            for page in ('student-mi-assessment', 'student-riasec-assessment'):
                assert get('/desk/' + page).status_code == 200
        response = get('/desk')
        assert response.status_code in (301,302,303,307,308) and response.headers['Location'].endswith(expected), ('desk guard', response.status_code,response.headers.get('Location'))
        print(role+': forgot email link → reset → /jcnp-login → login → '+expected+'; dashboard routing: PASS')
finally:
    connect()
    for email, role in users:
        frappe.delete_doc('User',email,ignore_permissions=True)
    frappe.db.commit()
    frappe.destroy()
