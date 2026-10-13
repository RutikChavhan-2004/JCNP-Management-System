# Original Excel questions for new RIASEC attempts

New RIASEC portal attempts now use the 42 question headers copied verbatim from
`data migration test results.xlsx`, sheet `riasec results`, D:AS. The previously
verified `services/riasec_historical_columns.json` validates the updated `fixtures/riasec_assessment_item.json` question bank: seven
questions per domain, in Realistic, Investigative, Artistic, Social, Enterprising,
Conventional order. Answers are never copied from the Excel or an older attempt.
The existing scoring rules and 1–4 answer scale remain unchanged.

The API bypasses historical assessment templates for RIASEC. MI retains its
existing question source and randomized order. Saved attempts retain their own
questions, child IDs and answers on refresh/resume, including the In Progress
attempt shown in the screenshot. Starting a new student's attempt displays the
original questions. Existing completed assessments use the separate admin
historical correction workflow; changing code does not bulk-correct them.

Historical RIASEC documents are no longer sources for new questions. Accordingly,
the obsolete shared-template correction block is removed. Exact Excel identity,
Completed Draft status, row counts, source fingerprint, permission, unrelated-data
and metadata checks remain in place. The oldest historical assessment can now be
corrected if it passes these checks. Older documentation describing that template
block applies to the previous release.

No database patch or assessment reset is required. Deploy the reviewed app version,
clear the site cache and hard-refresh the browser. Verify with a new assessment
attempt; resuming an existing attempt intentionally preserves its saved questions.
The original workbook and MI fixture are unchanged. The RIASEC fixture now contains only the original 42 question/domain records, with no saved student IDs or answers. Stable bank IDs and a synthetic bank parent provide the metadata required by Frappe fixture import.

## Push only this change

`api.py` also contains unrelated pending WhatsApp edits. Do not stage its entire
working copy. The dedicated patch stages only the five-line RIASEC bank routing
change against commit 3992196. The commands below were verified with a temporary
Git index; the real index was not changed by the agent.

```bash
cd /home/rutik/frappe-bench/apps/jcnp_management
git apply --cached --check tools/riasec_question_source.patch
git apply --cached tools/riasec_question_source.patch
git add jcnp_management/fixtures/riasec_assessment_item.json jcnp_management/services/riasec_question_bank.py jcnp_management/services/riasec_correction_safety.py jcnp_management/tests/test_riasec_question_bank.py jcnp_management/tests/test_riasec_correction_admin.py jcnp_management/tests/test_riasec_historical_correction.py tests/run_report_sync_local.py docs/riasec_original_questions.md tools/riasec_question_source.patch
git diff --cached --stat
git diff --cached --check
git commit -m "Use original Excel questions for new RIASEC assessments"
git push origin feature/jcnp-doctypes
```

Review the staged diff before committing; any previously staged unrelated files
should be unstaged individually. After push, verify GitHub CI and deploy the commit
through the existing Frappe Cloud app update flow. No cloud changes or push were
performed by the agent.

## Verification

The local regression suite passed 48/48 tests. An exact release snapshot, with
only the clean API change and related files, also passed 48/48 tests under a
logical `test_site` name and transactionally empty assessment tables. Hashes of
local assessment, Student, Parent Profile, Career Report and File tables matched
after rollback. New-question sourcing, seven-per-domain counts, original wording,
saved child IDs/answers on resume, historical correction and report refresh were
verified. Original Excel SHA256 and both fixture files remained unchanged.

## Approved local existing-attempt reset

On 2026-10-13 the user explicitly approved resetting only the screenshot's local
In Progress attempt. `RIASEC-Assessment-00004` / `Student-0007` on `s1.com` now
contains the 42 original questions and empty answers. Its ID, student, status and
start time were preserved. The old attempt is backed up privately in
`sites/s1.com/private/backups/riasec-question-reset-20261013-Student-0007.json`.
Unrelated assessment, Student, report, File and messaging hashes matched after
the reset. This was a one-off local action, not a deploy-time migration or a
cloud reset. Reload the local student page and answer the new questions.

Final fixture/reset verification: 49/49 local tests passed, including a check
that the fixture contains no student attempt IDs or saved scores. A local-only headless
Chrome session for the screenshot's student confirmed the original first question
on `/desk/student-riasec-assessment`. The temporary student session was removed.

## CI fixture installation fix (2026-10-13)

The question-only fixture in commit 16a1488 failed Frappe's native fixture import
with `KeyError: 'name'`. Unlike the runtime bank reader, Frappe scans and imports
every JSON in `fixtures/` during app installation and migration.
The 42 questions now have stable `jcnp-riasec-bank-...` names and child-table
metadata pointing to the synthetic `JCNP-RIASEC-QUESTION-BANK` source, not to an
existing student assessment. No question text/domain or student answers changed.
Native fixture import passed locally; the regression test imports twice inside
a rollback-only fixture and verifies unchanged assessments, students and reports.
The 50-test local suite passed; GitHub CLI is unauthenticated, so the next GitHub
run still needs to verify the entire hosted CI workflow.

Push this follow-up with:

```bash
cd /home/rutik/frappe-bench/apps/jcnp_management
git add jcnp_management/fixtures/riasec_assessment_item.json jcnp_management/tests/test_riasec_question_bank.py docs/riasec_original_questions.md
git diff --cached --stat
git diff --cached --check
git commit -m "Fix RIASEC fixture metadata for Frappe CI import"
git push origin feature/jcnp-doctypes
```
