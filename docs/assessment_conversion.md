# Local assessment conversion for standard Data Import

This utility converts `.xlsx` or UTF-8 CSV question/answer rows into two standard
Frappe Data Import CSVs. It only reads the explicitly selected Frappe site's
local database and writes files. `--site` is required and has no default;
`s1.com` and the CI `test_site` are both supported. Remote database connections
remain blocked.
It does not use `migration.py`, create accounts, import assessments, generate
reports, or call email/WhatsApp services. There is no whitelisted endpoint.

## Raw columns

One row per question response. Exact headers:

| Header | Required | Meaning |
| --- | --- | --- |
| `student` | Yes | Exact existing **Student document ID**; not name or login email. Keep identifiers as text in Excel. |
| `assessment_type` | Yes | `MI` or `RIASEC`; case-insensitive. |
| `question` | Yes | Question text from the current JCNP bank. |
| `score` | Yes* | Integer 1, 2, 3 or 4. Numeric Excel cells and strings such as `3.0` are accepted. |
| `completed_on` | No | Site-local ISO datetime, e.g. `2026-09-01 10:00:00`. |
| `started_on` | No | Same format; must not be after `completed_on`. |

*`answer` may replace `score`, but must contain the numeric 1–4 answer. Do not
provide both. Text answers such as “Agree” are rejected rather than guessed.
No `domain` column is needed or accepted. Unexpected or duplicate headers,
formula/error cells, ambiguous dates and timezone offsets are errors.
Use `--sheet` when an XLSX workbook has multiple nonempty worksheets. `.xls`
is not supported; save it as `.xlsx` or CSV first.

A timestamp may appear on one or several response rows. Distinct timestamps
for the same student/type are rejected. Missing timestamps stay blank; the
converter does not substitute the current date. Both target DocTypes support
`started_on` and `completed_on`. Imported records remain drafts (`docstatus=0`)
with `assessment_status=Completed`.

## Master selection and scoring

There is no standalone MI/RIASEC Question DocType. Questions are child rows:

| Type | Child DocType | Exact text field | Domain field | Current local bank |
| --- | --- | --- | --- | --- |
| MI | MI Assessment Item | `mi_assessment_item` | `domain` | 80 questions, 10 per domain |
| RIASEC | RIASEC Assessment Item | `question` | `domain` | 42 questions, 7 per domain |

Master selection follows `api.populate_assessment_questions`: the earliest
Completed assessment with items; if there are no Completed assessments, the
earliest assessment with items; otherwise the bundled fixture. Only text/domain
master data is read, never existing students' answer scores.

Question matching collapses whitespace and applies casefold only. Punctuation,
wording and spelling remain significant. No semantic, fuzzy, or domain guessing
is performed. Each normalized master question must be unique within its type,
and each student/type must answer every master question exactly once. Having
one question in every domain is insufficient when the bank contains more.

Domain average = sum of scores / number of responses in that domain.
Domain percentage = unrounded domain average / 4 × 100. Both are rounded to
2 decimals, matching current submission code. MI `total_score` is the sum of
all responses and `percentage` is total / (question count × 4) × 100.

Rank by the rounded domain average. MI ties use:
Linguistic, Logical Mathematical, Spatial, Bodily Kinesthetic, Musical,
Interpersonal, Intrapersonal, Naturalistic. RIASEC ties use:
Realistic, Investigative, Artistic, Social, Enterprising, Conventional.
Holland letters are R/I/A/S/E/C. Profile Band uses the highest rounded average:
High ≥3, Moderate ≥2, otherwise Emerging.

## Output and native import

From the bench root:

```bash
env/bin/python apps/jcnp_management/tools/convert_assessments.py \
  --site s1.com --input /absolute/path/raw_answers.xlsx \
  --output-dir /absolute/path/new_conversion_output
```

The output directory must not already exist. A valid run writes:

- `mi_assessment.csv`
- `riasec_assessment.csv`
- `validation_report.json`

An invalid run writes **only** the validation report and exits with code 1.
All CSV output is blocked if any input/master validation error exists.
A type with no response groups gets a header-only CSV, not a fabricated result.

### Validate against destination Student IDs exported as CSV

When the destination Students do not exist locally, export their exact Student
document IDs into a UTF-8 CSV with a column named exactly `student`. Other columns
are allowed. Keep IDs as text, preserving case and leading zeros. Empty files,
missing or duplicate headers, blank/padded IDs, and malformed rows are rejected.
Repeated IDs count once. No Student records are created locally.

For a full 52-student batch containing historical MI responses and current RIASEC
responses, run from the local bench root:

```bash
env/bin/python apps/jcnp_management/tools/convert_assessments.py \
  --site s1.com \
  --input /absolute/path/52_students_raw_answers.xlsx \
  --student-reference-file /absolute/path/live_students.csv \
  --allow-historical-mi-79 \
  --output-dir /absolute/path/new_52_student_conversion
```

Reference mode validates each raw Student ID against the CSV, while reading the
same local question masters and applying the same scoring. Any unknown ID blocks
all output CSVs. Local Student existence and local assessment duplicates are not
queried for validation in this mode. The report records the reference file path
in `student_validation_source`, its unique ID count in `student_reference_count`,
and `destination_existing_assessments_checked: false`. The reference CSV cannot
prove that the destination has no existing assessments; review destination
duplicates before importing. Local assessments may still supply question masters.

`--allow-historical-mi-79` permits only the approved MI dataset missing
“I enjoy observing and learning about plants, animals, and the natural world.”
from the 80-question master. It does not permit other missing MI questions or
relax RIASEC's exact 42-question requirement. Omit the flag for current 80-question
MI data. Without `--student-reference-file`, local Student and existing-assessment
validation remains unchanged.

Each CSV contains parent fields on the first row of each assessment and blank
parent columns on its remaining child rows. Frappe accepts dotted child columns:
`assessment_items.mi_assessment_item` (MI) or `assessment_items.question`
(RIASEC), plus `assessment_items.domain` and `assessment_items.score`.
No second child-table import is needed.

The child table is not mandatory in the schema, and the controllers contain no
score recalculation. Summary-only imports can pass validation, but are not safe
for a full migration: portal question views and report raw-response pages use
these rows. The converter therefore always includes all responses.

Every parent gets a stable `name`: `MI-RAW-` or `RIASEC-RAW-` plus the first
24 hex characters of SHA-256 of the exact Student ID. The native importer honors
this ID; repeating an **Insert New Records** import is rejected instead of
creating a second copy. Conversion also rejects students with any existing
local assessment of that type. Each assessment parent also has a database-unique
`student` Link, so the destination blocks a second assessment of the same type
even with a different document ID, through Data Import, API/document inserts,
low-level inserts, or concurrent writes. Updating the same document is allowed.
Resolve existing records separately; this utility does not overwrite, delete
or merge them. The converter's existing-record check is a local snapshot; the
database constraint is the final destination safeguard.

Before deploying the unique constraint, check the destination for duplicate
Student groups in both assessment tables. Existing duplicates prevent schema
migration; they must be reviewed separately. The migration never automatically
deletes or merges historical assessments. Normal DocType schema sync creates
the unique indexes; no separate command is required.

Use standard Data Import, choose the matching Assessment DocType and
**Insert New Records**. Upload its CSV, keep **Don't Send Emails** enabled and
**Submit After Import** disabled, review the native preview, then import.
Import requires the matching Student records to exist on the destination site.
Native Data Import now generates the Career Report automatically when both
assessments are Completed. The assessment controller calls the existing report
service while the native `in_import` flag is active, so existing notification
suppression still applies. The first assessment alone produces no report; the
second completed import produces the PDF. An existing Generated report is reused.
PDF failures surface in the native import log. Assessments imported before this
trigger was added can use the existing authorized Generate Career Report action.

**Local prerequisite:** MI/RIASEC must have Allow Import enabled and System
Manager/JCNP Admin must have import permission. This has now been explicitly
approved and applied on local `s1.com`; the JSON schemas include the same settings
for a later normal schema sync. No Cloud deployment has been performed. The
integration runner checks the persisted configuration and native Data Import
selector rather than overriding metadata.

## Validation report

The JSON includes `schema_version`, `valid`, `source_rows`, `question_masters`
(counts and SHA-256 fingerprint), `errors`, `incomplete_assessments`, and
`assessments` with derived fields for complete groups. The CLI also records
`site` and `source_file`. Input-file/header errors use `invalid_input`.
Student-reference file errors use `invalid_student_reference` and are reported
before opening the local database connection.

Errors carry a `code` plus applicable `row` (Excel/CSV line including header),
`student`, `assessment_type`, `question`, `master_ids`, `domains`, `field`, or
`value`. Codes include:

- `unmatched_question`, `ambiguous_question`, `ambiguous_response`
- `duplicate_response`, `invalid_score`
- `missing_domains`, `incomplete_assessment`
- `unknown_student`, `missing_student`, `invalid_assessment_type`, `existing_assessment`
- `invalid_timestamp`, `conflicting_timestamps`, `invalid_time_order`
- `empty_question_master`, `invalid_master_question`, `master_missing_domains`

`incomplete_assessments` lists Student/type pairs, valid/required question counts,
missing questions, and missing domains. Fix all errors and rerun into a fresh
directory. The utility never silently imports only the valid subset.

## Dummy examples and verification

[Example input](examples/assessment_conversion/raw_answers.csv) contains 122
synthetic responses using current local question text, with the placeholder
Student ID `CONVERSION-DEMO-STUDENT`. It is documentation, not a real Student or
production data. It will correctly fail Student validation unless that exact
ID exists. Do not import these examples as actual student results.

[Example MI output](examples/assessment_conversion/valid_output/mi_assessment.csv),
[example RIASEC output](examples/assessment_conversion/valid_output/riasec_assessment.csv),
[successful report](examples/assessment_conversion/valid_output/validation_report.json),
and [error report](examples/assessment_conversion/invalid_validation_report.json)
show exact headers, first rows and child continuation rows.

Run pure regressions from the app root:

```bash
../../env/bin/python -m unittest jcnp_management.tests.test_assessment_conversion
```

Run the explicit local integration check from the bench root:

```bash
env/bin/python apps/jcnp_management/tests/run_assessment_conversion_local.py
```

The runner is restricted to `s1.com` and a loopback/local database. It creates
only dummy profiles, parses generated CSVs through the actual Data Import
controller and `Importer.import_data`, and validates real stored parent/child
records. Commits and per-payload rollback boundaries are intercepted so all
dummy rows are rolled back at exit; approved import permissions are retained.
Attachment reads use temporary CSVs; the real Career Report service/PDF builder
runs, with report file storage intercepted to `/tmp`. Email transport/queue and
WhatsApp delivery are intercepted and asserted unused. No background import or
production data is processed.
