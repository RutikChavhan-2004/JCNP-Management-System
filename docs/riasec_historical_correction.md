# Historical RIASEC correction: local-only test and offline preparation

On 12 October 2026 the confirmed original workbook was
`/home/rutik/Downloads/data migration test results.xlsx`. Its `riasec results`
worksheet contains 51 attempts and exactly 45 columns: completion timestamp,
email, student ID and 42 answer columns. The migration-specific manifest freezes
the exact original wording and column order. The MI worksheet is ignored.

| Excel columns | Domain | Questions |
| --- | --- | ---: |
| D:J | Realistic | 7 |
| K:Q | Investigative | 7 |
| R:X | Artistic | 7 |
| Y:AE | Social | 7 |
| AF:AL | Enterprising | 7 |
| AM:AS | Conventional | 7 |

`Student-0039` occurs twice. Student ID alone is insufficient; normal matching
requires exact student ID plus site-local completion datetime, with no rounding,
timezone conversion, nearest-date or email-only fallback. Duplicate identity
pairs, missing identities, formulas, invalid scores and changed headers stop
correction. Email is supplementary evidence, not an automatic identity mapping.

## Local commands

Run from `/home/rutik/frappe-bench`. The utility rejects all sites except `s1.com`
before Frappe initialization, and rejects remote DB hosts. It operates on **one**
explicitly selected existing assessment. Dry-run is the default. It never submits
a document, changes question fixtures, creates students or touches MI records.

The existing local dummy assessment for Student-0006 was selected. Its local
completion timestamp differs from the original Excel; `--local-dummy-test` is
an explicit testing override, requires an exact Excel row for the same student,
and preserves the local timestamp. This override must never inform production
matching. The local database is not a production copy.

```bash
mkdir -p local-test-data/riasec-correction-20261012

env/bin/python apps/jcnp_management/tools/correct_riasec_historical.py \
  --site s1.com \
  --excel '/home/rutik/Downloads/data migration test results.xlsx' \
  --assessment RIASEC-RAW-3dfd0332e53b52002f949b50 \
  --excel-row 5 --local-dummy-test --dry-run \
  --report /home/rutik/frappe-bench/local-test-data/riasec-correction-20261012/dry-run.json

env/bin/python apps/jcnp_management/tools/correct_riasec_historical.py \
  --site s1.com \
  --excel '/home/rutik/Downloads/data migration test results.xlsx' \
  --assessment RIASEC-RAW-3dfd0332e53b52002f949b50 \
  --excel-row 5 --local-dummy-test --apply \
  --approved-report /home/rutik/frappe-bench/local-test-data/riasec-correction-20261012/dry-run.json \
  --report /home/rutik/frappe-bench/local-test-data/riasec-correction-20261012/applied.json

env/bin/python -m unittest jcnp_management.tests.test_riasec_historical_correction -v
```

These commands have already run successfully. Reports never overwrite existing
files; for another run choose new report names and first generate a fresh dry-run.
The reviewed plan includes the workbook hash, selected attempt, complete parent
before-image and fingerprints of protected tables/fixtures. Apply locks the
parent, rejects stale plans, replaces the child table using verified source
triples, saves through native Frappe validation and verifies before committing.
Child IDs are regenerated; both old and new IDs are retained in the audit.
Any verification failure rolls the transaction back. Notifications are suppressed.
The 18:06 local DB/config/public/private backup set is required and its gzip
integrity is checked before running. This dated requirement intentionally limits
this tested utility to this local test environment.

Calculation matches the effective `api.submit_riasec_assessment`: domain mean
rounded to 2 decimals, percentage from the unrounded mean / 4 × 100 rounded to
2 decimals; rounded means rank descending with R-I-A-S-E-C tie order. Holland
Code takes the top three initials. High starts at 3, Moderate at 2, otherwise
Emerging. The tests execute the API's pure calculation block for equivalence.
The assessment controller originally did not recalculate scores on ordinary save;
the later synchronization fix now does so for Completed assessments with items.
New assessments can use the earliest populated Completed assessment as a shared
question template. This is `RIASEC-Assessment-00002` locally, a different untouched
record. The utility refuses to correct that effective shared template as well
as preserving the bundled fixtures and parentless question rows.
The API is not invoked because it changes completion metadata, commits internally
and can generate career reports.

The committed result has 42 exact source pairs and Holland Code **REI**. Student
link, ID, completion timestamp `2026-09-01 10:30:00`, Draft status, and unrelated
metadata remain intact. Other RIASEC records/child rows, all MI data, students,
question fixtures, career reports, files and messaging tables kept fingerprints.
Completed saves now also synchronize the selected student's Career Report/PDF
through controller hooks. Unrelated reports/files remain protected. The original
local correction audit predates this synchronization change; see
`assessment_report_sync_and_mi_order.md` for the later report refresh verification.

Audit artifacts and comparison are under
`local-test-data/riasec-correction-20261012/`. Local browser verification reopens
the assessment at
`http://localhost:8000/app/riasec-assessment/RIASEC-RAW-3dfd0332e53b52002f949b50`.
All displayed result checks and 42 loaded pairs passed. The temporary UI session
was removed. **Do not click Submit on this historical Draft.**

## Production preparation — no cloud operations performed

There is no production export in this workspace. Consequently no production
match, mismatch count or executable production migration is claimed. The local
dummy data cannot establish production identity or scores. Cloud access, imports,
GitHub pushes and deployment were not performed. The local apply tool deliberately
cannot run against production.

For later authorized work, obtain a fresh production export independently and
place it locally. Preserve a secure immutable copy and record export time,
source site, schema/version and SHA-256. Export each selected parent's full
document including assessment items with stable child IDs, idx, parent linkage,
question, domain and score; all result fields; student ID; completion/started
timestamps; modified; docstatus and assessment_status. Export student identity
references separately to verify IDs have not been remapped; consult email only
as supporting evidence. Include all relevant attempts so duplicates are visible.

Offline reconciliation accepts this JSON envelope:

```json
{
  "source_site": "jcnpblr.frappe.cloud",
  "exported_at": "<actual export timestamp>",
  "assessments": ["<full document objects, not names>"]
}
```

The placeholder above documents the schema; it is not an import or real export.
Once the real export is supplied, this command reads **local files only**:

```bash
env/bin/python apps/jcnp_management/tools/reconcile_riasec_export.py \
  --excel '/home/rutik/Downloads/data migration test results.xlsx' \
  --export /absolute/local/path/to/fresh-production-export.json \
  --report /absolute/local/path/to/new-reconciliation-report.json
```

The report identifies mismatches, already-correct records, unmatched records,
ambiguous duplicate identity pairs, invalid identities/items, submitted/cancelled
records and non-Completed records. It also lists Excel attempts not matched.
Exact question/domain/score multisets are compared, never old child index versus
Excel position. The proposed complete source pairs and derived results are
reported for review. This command contains no Frappe/database/cloud access.
Distinct timestamps for Student-0039 are separate attempts; duplicate exact
student/timestamp pairs are blocked. Review changed scores and aggregates even
when wording differs, and explicitly resolve all identity discrepancies before
selecting an execution allowlist. Preserve unrelated production metadata.

Before any later production execution, after explicit authorization:

1. Take a fresh full DB plus public/private files/config backup through the
   approved production backup workflow. Verify completeness, encryption/access,
   retention and a successful restore on an isolated staging site.
2. Retain full parent/child before-images and their hashes, the verified source
   workbook, reconciliation report, approved exact assessment allowlist, code
   version and production schema. Pause writes to selected assessments or use
   row locks and optimistic modified/before-image checks.
3. Develop/review a separate production execution mechanism for the actual
   schema and document statuses. Do not bypass submitted-document validation;
   do not submit historical Drafts. The current local-only tool is not that
   mechanism. Rehearse against an isolated fresh production restore without
   outgoing communications, regenerating PDFs only if separately authorized.
4. Produce fresh per-assessment production dry-runs and stop on stale state,
   unmatched/ambiguous identity, extra/missing answers or unapproved records.
   Review the concrete plan and obtain explicit approval for that allowlist.
   No bulk update is authorized by the local test.
5. Execute bounded transactions only after that approval. Verify all 42 exact
   pairs, seven per domain, derived results, metadata, document status and
   protected records before each commit; keep a private before/after audit.
6. Roll back failed uncommitted transactions immediately. For a committed
   correction, restore selected parent/child before-images through a separately
   reviewed restoration routine, including old child IDs and original results,
   with after-image checks to avoid overwriting subsequent legitimate edits.
   Verify restored metadata and side-effect tables. If selective restoration
   cannot safely recover the state, stop and use the tested full-site backup
   recovery procedure with explicitly approved downtime and a plan to preserve
   legitimate changes since the backup. Never blindly restore over newer data.

These are preparation steps for later approval; none has been executed on cloud.
