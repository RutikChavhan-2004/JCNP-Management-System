# Direct historical RIASEC application

The user requested actual cloud correction without a dry-run prerequisite.
The non-whitelisted `riasec_historical_apply.apply_selected` performs one
explicit correction through native document save. It executes inside an already
initialized bench site; it does not connect to cloud over HTTP/SSH. The original
local dummy utility remains local-only and retains its previous dry-run defaults.

Required before invoking on production: deploy the tested report synchronization
code and Career Report fingerprint schema; make a fresh recoverable production
backup; securely copy the unchanged original Excel to the intended server;
verify authorized server/site access and select the existing assessment ID.
`openpyxl` is now declared in pyproject.toml for workbook parsing on that server.
Do not copy local dummy data or test artifacts into production.

On the intended server, from its bench directory, the execution shape is:

```bash
bench --site jcnpblr.frappe.cloud execute \
  jcnp_management.services.riasec_historical_apply.apply_selected \
  --kwargs '{"excel":"/ABSOLUTE/PRIVATE/PATH/data migration test results.xlsx","assessment":"RIASEC-RAW-3dfd0332e53b52002f949b50","audit_path":"/ABSOLUTE/PRIVATE/PATH/new-correction-audit.json"}'
```

The filesystem paths are placeholders, not verified cloud paths. Do not run this
command until the original workbook and execution environment are actually in
place. This command applies directly, without `--dry-run` or an approved dry-run
JSON. A private before/after audit is still required and is written before commit.
The directory must already exist; audits never overwrite existing files.

Each call supports one explicit existing assessment ID. It requires System
Manager or JCNP Admin, exactly one Excel student ID + completed_on match, exactly one DB
assessment for that identity, Completed status and docstatus=0. The user-provided
original Excel's 42 columns/domain order and integer answers are validated.
No nearest timestamp, student-only fallback or local-dummy override is permitted.
Unmatched/duplicate identities stop the correction. Submitted/cancelled records
are not bypassed or submitted.

The earliest populated Completed assessment is currently a shared source for
new RIASEC attempts. Correcting it would change the effective new-question bank,
so the utility refuses that record. Preserving that template independently must
be resolved before it can be included in any complete 50-student correction.
No guarantee that all 50 records are eligible is made without their actual data.

The operation locks the selected parent, replaces its complete child table with
verified original pairs, recalculates results and synchronizes its Career Report
and PDF when MI is also Completed. It preserves IDs, student/completion metadata
and Draft status, suppresses outbound notifications, verifies unrelated tables
and fixtures, and checks the report's source fingerprint. A failure rolls back
the operation's savepoint. Audit status explicitly distinguishes pending commit
from committed; an audit finalization failure after commit is reported as such.

No bulk updater is included. More records require verified explicit IDs and a
separately approved execution scope; no production scores are taken from local
fixtures. Run in a controlled maintenance window to avoid unrelated concurrent
writes causing the protection fingerprints to fail.

Local regression command:

Verified locally: **34 tests passed, zero failures/errors/skips**, including
actual direct-apply saves and report regeneration on rollback-only fixtures.
Detailed output is in `local-test-data/report-sync-20261012/direct-apply-tests.log`.

```bash
env/bin/python apps/jcnp_management/tests/run_report_sync_local.py
```

The direct path is tested on isolated local fixtures with a workbook created
specifically for those test student identities; the original Excel is not edited.
Tests cover real saves without a dry-run, score/question replacement, existing
report refresh, timestamp mismatch and duplicate refusal, plus prior MI/report
regressions. Fixture commits are mocked and fixtures are rolled back. Neither
test fixtures nor their test workbook are production mapping evidence.

Cloud execution remains pending actual deployment and authorized access details.
No cloud data has been changed by preparation or local tests.

For operators without terminal access, the existing admin dashboard now includes
private upload/match/apply. See `riasec_dashboard_correction.md` for exact push and
post-deployment steps; the browser API never accepts arbitrary server file paths.
