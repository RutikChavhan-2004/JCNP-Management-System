# Project structure

JCNP follows Frappe's app/module layout. The two `jcnp_management` directories
have different purposes; do not merge them.

| Location | Responsibility |
| --- | --- |
| `jcnp_management/api.py` | Existing API endpoints and compatibility imports; keep dotted paths stable. |
| `jcnp_management/services/` | Shared logic not tied to a Desk or website page. `notifications.py` owns registration email rendering and sending. |
| `jcnp_management/jcnp_management/doctype/` | DocType schemas, controllers, client scripts and database integration tests. |
| `jcnp_management/jcnp_management/page/` | Native Desk Page entry points and their assets. |
| `jcnp_management/jcnp_management/web_form/` | Standard Frappe Web Form definitions and scripts. |
| `jcnp_management/www/` | Website routes and their controllers/assets. |
| `jcnp_management/public/` | Served assets. The student dashboard bundle here is generated from the frontend source. |
| `student_dashboard_frontend/` | Student Vue frontend source and build tooling. |
| `jcnp_management/workspace_sidebar/` | Versioned portal sidebar definitions. |
| `jcnp_management/fixtures/` | Versioned configuration imported by Frappe. |
| `jcnp_management/patches/` | Versioned migrations; keep historical patches for upgrades. |
| `jcnp_management/tests/` | Canonical Frappe-compatible Python test suite, including isolated service contracts. |
| `tests/` | Standalone JavaScript tests and explicit manual end-to-end runners. |
| `docs/` | Maintainer documentation and migration notes. |

## Changes and compatibility

- Put new shared business logic in a focused service module. Extract existing
  logic incrementally, with tests, rather than moving the entire API at once.
- Preserve existing `jcnp_management.api.*` names referenced by hooks, web forms,
  client scripts or database configuration. Notification helpers remain available
  there as compatibility exports.
- Do not classify a controller, migration, fixture or public API as unused solely
  because a repository search finds no caller: Frappe and site configuration may
  load it dynamically.
- Edit Vue source, then run `npm run build` inside `student_dashboard_frontend`.
  Do not hand-edit the generated bundle or source map.
- Keep database integration tests beside their DocType. Mock outgoing emails;
  use local test records, not a production site, for automated checks.

## Verification

From the app root, using the bench Python environment:

```bash
bench --site <local-site> run-tests --app jcnp_management
node tests/student_sidebar.test.cjs
git diff --check
```

For a focused DocType run from the bench root, with tests enabled on a local test site:

```bash
bench --site <local-site> run-tests --doctype 'Interest Registration' --skip-before-tests
```

The notification tests cover compatibility imports, credential emails for all
three account types, existing-account emails without password resets, and consent
links. They mock transport and do not prove delivery to an inbox.
