"""Isolated role-ordering tests: no site, database, hooks, or notifications.

Compile the actual helper from api.py without importing its notification services.
All Frappe access is replaced with a strict in-memory double.
"""

import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock


ROLES = ("JCNP Student", "JCNP Parent", "JCNP Navigator")
API_PATH = Path(__file__).resolve().parents[1] / "api.py"


def load_helper(frappe):
    tree = ast.parse(API_PATH.read_text())
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                    and node.name == "create_jcnp_user")
    namespace = {"frappe": frappe}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(API_PATH), "exec"), namespace)
    return namespace[function.name]


class FakeUser(SimpleNamespace):
    def __init__(self, **values):
        values["roles"] = [SimpleNamespace(**row) for row in values.get("roles", [])]
        super().__init__(**values)
        self.writes = []

    def append(self, field, row):
        getattr(self, field).append(SimpleNamespace(**row))

    def _write(self, action):
        # Regression contract: every persistence call must already carry a role.
        assert self.roles, "User was persisted before role identification"
        self.writes.append((action, [row.role for row in self.roles]))
        self.name = self.email

    def insert(self, **kwargs):
        self._write("insert")

    def save(self, **kwargs):
        self._write("save")


class JCNPUserRoleTests(unittest.TestCase):
    def make_helper(self, existing=None, missing=False, disabled=False):
        def throw(message):
            raise ValueError(message)

        def get_value(doctype, filters, field):
            if doctype == "Role":
                return int(disabled)
            return existing.name if existing else None

        def get_doc(*args):
            if isinstance(args[0], dict):
                return FakeUser(**args[0])
            return existing

        frappe = SimpleNamespace(
            throw=throw,
            db=SimpleNamespace(exists=Mock(return_value=not missing),
                               get_value=Mock(side_effect=get_value)),
            get_doc=Mock(side_effect=get_doc),
        )
        return load_helper(frappe), frappe

    def test_new_student_parent_navigator_have_role_on_first_insert(self):
        for role in ROLES:
            with self.subTest(role=role):
                helper, frappe = self.make_helper()
                result = helper(" Person@Example.test ", "First", "Last", role)
                data = frappe.get_doc.call_args.args[0]
                self.assertEqual(data["roles"], [{"role": role}])
                self.assertEqual(data["user_type"], "Website User" if role == ROLES[2] else "System User")
                self.assertEqual(data["send_welcome_email"], 0)
                self.assertEqual(result, {"name": "person@example.test", "is_new": True})

    def test_existing_users_receive_only_current_required_role_in_one_save(self):
        for role in ROLES:
            with self.subTest(role=role):
                user = FakeUser(name="person@example.test", email="person@example.test",
                                enabled=0, user_type="Website User", first_name="", last_name="",
                                roles=[{"role": "Unrelated Role"}])
                helper, _ = self.make_helper(existing=user)
                self.assertEqual(helper(user.email, "First", "Last", role)["is_new"], False)
                self.assertEqual(user.writes, [("save", ["Unrelated Role", role])])
                self.assertEqual((user.enabled, user.first_name, user.last_name), (1, "First", "Last"))

    def test_existing_matching_users_do_not_save_or_duplicate_roles(self):
        for role in ROLES:
            with self.subTest(role=role):
                user = FakeUser(name="person@example.test", email="person@example.test", enabled=1,
                                user_type="Website User" if role == ROLES[2] else "System User",
                                first_name="Original", last_name="Name", roles=[{"role": role}])
                helper, _ = self.make_helper(existing=user)
                helper(user.email, "Replacement", "Name", role)
                self.assertEqual(user.writes, [])
                self.assertEqual(user.first_name, "Original")
                self.assertEqual([row.role for row in user.roles], [role])

    def test_invalid_or_ambiguous_input_fails_before_user_access(self):
        for role in (None, "", "Student", "JCNP Admin", "JCNP Student,JCNP Parent",
                     [ROLES[0], ROLES[1]], {"role": ROLES[0]}, 1):
            with self.subTest(role=role):
                helper, frappe = self.make_helper()
                with self.assertRaisesRegex(ValueError, "single valid"):
                    helper("person@example.test", "First", "Last", role)
                frappe.get_doc.assert_not_called()
                frappe.db.get_value.assert_not_called()

    def test_missing_and_disabled_roles_fail_before_existing_user_mutation(self):
        for role in ROLES:
            for condition, message in (("missing", "does not exist"), ("disabled", "disabled")):
                with self.subTest(role=role, condition=condition):
                    user = FakeUser(name="person@example.test", email="person@example.test",
                                    enabled=0, user_type="Website User", first_name="", last_name="")
                    helper, frappe = self.make_helper(existing=user, **{condition: True})
                    with self.assertRaisesRegex(ValueError, message):
                        helper(user.email, "First", "Last", role)
                    frappe.get_doc.assert_not_called()
                    self.assertEqual(user.writes, [])
                    self.assertEqual((user.enabled, user.first_name, user.roles), (0, "", []))

    def test_email_and_administrator_guards_remain(self):
        for email in (None, "administrator", "admin@example.com"):
            with self.subTest(email=email):
                helper, frappe = self.make_helper()
                with self.assertRaises(ValueError):
                    helper(email, "First", "Last", ROLES[0])
                frappe.get_doc.assert_not_called()


if __name__ == "__main__":
    unittest.main()
