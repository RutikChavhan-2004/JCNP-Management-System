# Correct historical RIASEC from the existing admin dashboard

Terminal access is no longer needed to apply a correction. The workflow is
connected to the existing dashboard under **Assessments → RIASEC Results →
Correct historical RIASEC**. Upload and exact matching are read-only for
assessments; **Apply selected corrections** performs real writes. This is not
Frappe Data Import and does not insert new students or assessments.

Both `/desk/admin-dashboard#assessments` and `/admin-dashboard#assessments`
show the action for JCNP Admin/System Manager. The Desk page passes its role
flag to the shared runtime and loads the updated runtime version. After updating
local code, clear the site cache and hard-refresh an already-open Desk page.

## Push commands (run manually, in this order)

The release manifest includes only the 30 explicit files for the assessment/report
fixes and dashboard workflow. It excludes original Excel files, local dummy data,
test reports, unchanged question fixtures, unrelated API/hooks changes and the
untracked WhatsApp/assignment features. The dashboard JS also retains its two
pre-existing WhatsApp settings display additions; review that small existing diff
along with the new workflow. Those optional labels require no WhatsApp backend
modules and safely fall back when the settings are absent.

```bash
cd /home/rutik/frappe-bench/apps/jcnp_management
```

```bash
git status --short
```

```bash
cat tools/riasec_release_files.txt
```

```bash
xargs -d '\n' git add -- < tools/riasec_release_files.txt
```

```bash
git diff --cached --stat
```

```bash
git diff --cached --check
```

Review staged content. If unrelated files were already staged, unstage those
specific paths before committing; do not discard their working changes.

```bash
git commit -m "Add admin dashboard RIASEC correction and report synchronization"
```

```bash
git push origin feature/jcnp-doctypes
```

These commands have not been executed by the agent. The inspected current branch
is `feature/jcnp-doctypes` and the remote name is `origin`. If Frappe Cloud tracks
another app branch, merge the reviewed commit into that connected branch rather
than assuming this branch is deployed automatically.

## After pushing

1. Take a fresh recoverable production database/files/config backup from Frappe
   Cloud. Rehearse the release on isolated staging before using real records.
2. In the app's Frappe Cloud bench group, deploy/update the reviewed app version
   to the intended site. Verify the site migration succeeds and the additive
   Career Report `assessment_fingerprint` field is synchronized. `openpyxl` must
   be installed from the new pyproject dependency. Pushing code alone does not
   change historical question-answer pairs.
3. Log in as **JCNP Admin or System Manager**, open the existing Admin Dashboard,
   and hard-refresh the browser if an older script is cached. JCNP Manager alone
   can view its existing dashboard but cannot use this correction action.
4. Open **Assessments → RIASEC Results → Correct historical RIASEC**.
5. Choose the unchanged `data migration test results.xlsx`, then click **Upload
   and match**. The workbook is stored privately on the current site; no manual
   server upload or terminal command is needed. The MI sheet is not imported.
6. Review each row's student, assessment ID, completion timestamp, current and
   expected Holland Code, and optional original 42 pairs. Only exact student ID
   plus completion timestamp matches receive selectable checkboxes. No checkbox
   is selected by default; **Select all eligible records** is an explicit action.
7. Select the intended records, click **Apply selected corrections**, then confirm
   the displayed number. One selected record is applied per POST request and
   committed atomically with its private audit attachment. No dry-run JSON is
   required. Status and current PDF are updated after each successful operation.
8. Download the **audit** link and open **Career Reports → PDF** to verify latest
   wording and results. Reports regenerate when both MI and RIASEC are Completed,
   including historical Drafts. Assessment IDs, student links, completion dates
   and Draft status are preserved. Notifications are suppressed during repair.

Blocked records are never submitted or force-updated. The shared assessment used
as the source of new RIASEC questions is deliberately blocked so the new-attempt
question master does not change. Submitted/cancelled, incomplete, unmatched or
duplicate-identity records also remain blocked. Therefore all 50 students cannot
be promised eligible without actual production matching; resolving a shared
template or identity discrepancy needs a separately verified plan.

If a record fails, the browser stops processing the selection. Earlier successful
records stay committed; the failed request rolls back. Match the workbook again
and inspect the error before retrying. Changed assessment/source data, expired
one-hour selections and replayed tokens are rejected. There is no automatic
background bulk migration on app installation/deployment.

## Implementation and verification

- `services/riasec_correction_admin.py`: POST-only upload/match/apply endpoints,
  admin roles, upload limits, strict original schema, private same-owner files,
  site-root path checks, user/site/source/before-image-bound expiring selections.
- Existing dashboard `index.py`, `index.html`, `index.js`: role-gated button,
  native portal modal, direct file upload, explicit record selection, sequential
  application, success/error progress and private audit links. The modal uses
  DOM HTML without loading Desk form controls. Row variable names avoid the
  website renderer's reserved `index` context substitution.
- `riasec_historical_apply.py`: browser callers can defer commit so native Frappe
  POST commits correction and audit in the same transaction. Terminal callers
  retain direct-apply behavior. Both JCNP Admin and System Manager are allowed.

Local suite: **44 tests passed, no failures/errors/skips**. Coverage includes a
genuine JCNP Admin without System Manager, private upload, read-only matching,
score/report refresh, private audit attachment, guest/other-user rejection,
stale/replayed selections, source changes, POST-only routes, blocked identities,
and all earlier report/MI/randomization/native-import regressions.

Real Chrome test on local s1.com exercised upload, matching, selection,
confirmation, actual apply and audit link on a clearly named isolated dummy
student: ERI → REI. Its dummy student/parent/assessments/report, temporary workbook,
audit/PDF files and temporary browser session were removed afterward. Original
student/assessment/report hashes remained unchanged. The original Excel and
question fixtures were not modified. Artifacts are private under
`local-test-data/riasec-admin-20261012/` and must not be pushed.

Local test command:

```bash
env/bin/python apps/jcnp_management/tests/run_report_sync_local.py
```

No Git staging, commit, push, cloud connection or production deployment was
performed during implementation and local verification.

### Desk route verification (2026-10-12)

A headless Chrome check on local `/desk/admin-dashboard#assessments` confirmed
the role flag, RIASEC correction button, Excel-upload dialog and Apply action.
This check did not upload or correct any assessment. Evidence is stored locally
in `local-test-data/riasec-admin-20261012/desk-ui-verification.json` and
`desk-correction-ui.png`; the temporary Administrator session was removed.
The browser also reported pre-existing sidebar route and asset-loader exceptions;
these did not prevent the correction button/dialog checks from passing.

### CI fixture correction (2026-10-13)

The pushed tests failed when correction integration fixtures ran under the
GitHub workflow's `test_site` name: the real correction site allowlist only
accepts `s1.com` and `jcnpblr.frappe.cloud`. The rollback-only integration fixture
now mocks that guard at both import locations; the separate unit test explicitly
verifies that the real application guard continues to reject CI site names.
The fixture also creates its own separate shared RIASEC template, so corrections
do not depend on historical data already present in the local database.

Local reproduction using the committed app snapshot, logical `test_site` name
and transactionally emptied assessment tables produced 7 errors before the fix.
With the fixture change, all 44 tests passed; hashes of assessment, Student,
Parent Profile, Career Report and File tables were identical after rollback.
The normal local suite also passed all 44 tests. This simulated the relevant CI
state locally; the actual GitHub run log was unavailable and the next GitHub run
still needs to confirm the complete workflow. No cloud data was changed.
