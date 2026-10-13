# RIASEC report synchronization and saved MI question order

Implemented and verified on local `s1.com` only, 12 October 2026. No cloud
connection, production import, GitHub push or deployment was performed.

## Root causes

RIASEC's controller previously ran only the native-import report trigger. Normal
Completed Draft saves neither recalculated scores nor refreshed a report. Career
Reports are persisted database records with attached private PDFs, not dynamic
views of assessment children. The generator returned any existing Generated PDF
without checking its source assessment data. Locally Student-0006's assessment
held REI while Career-Report-00004 still held IES.

MI population copies a saved assessment template (or falls back to the bundled
fixture). No creation-time shuffle/interleaving occurred. The frontend renders
the saved child sequence without shuffling. The bundled MI fixture has 80
questions, ten per domain; runtime templates can have historical counts. This
fix preserves the exact selected bank's counts rather than forcing a new total.

## Changes

| File (relative to app root) | Change |
| --- | --- |
| `jcnp_management/services/assessment_results.py` | Shared pure RIASEC calculation matching effective submission rules. |
| `jcnp_management/services/notification_suppression.py` | Transport-independent notification suppression; release does not require unrelated untracked WhatsApp code. |
| `jcnp_management/jcnp_management/doctype/riasec_assessment/riasec_assessment.py` | Recalculate Completed items in validate; synchronize the report on ordinary saves, including Drafts. |
| `jcnp_management/career_report_service.py` | Content fingerprint, refresh stale existing reports in place, serialize generation, use a new PDF URL for changed content, suppress repeated report notifications. |
| `jcnp_management/jcnp_management/doctype/career_report/career_report.json` | Add hidden read-only `assessment_fingerprint`. |
| `jcnp_management/services/assessment_question_order.py` | Shuffle questions within domains and interleave shuffled domain rounds. |
| `jcnp_management/jcnp_management/doctype/mi_assessment/mi_assessment.py` | Mix only new normal unfinished attempts in before_insert; synchronize Completed reports. |
| `jcnp_management/services/riasec_historical_correction.py` | Reuse the live RIASEC calculation instead of duplicating its business rules. |
| `tools/correct_riasec_historical.py` | Allow the selected student's report/PDF synchronization while continuing to protect unrelated reports/files. |
| `jcnp_management/tests/test_assessment_report_sync.py` | Pure regressions and rollback-only integration tests. |
| `tests/run_report_sync_local.py` | Local-only regression runner. |
| `tests/verify_selected_report_local.py` | Scoped local Student-0006 report refresh, original Excel/PDF verification and private audit. |
| `docs/assessment_report_sync_and_mi_order.md` | This implementation, verification and rollout guide. |
| `docs/riasec_historical_correction.md` | Update historical-tool behavior to document automatic report synchronization. |

Other pre-existing worktree changes were left intact. The original Excel and both
assessment question fixtures were not changed. No frontend changes are needed.

### RIASEC calculations and report freshness

Completed assessments with child answers use the existing domain means and
percentage formula: round each mean to two decimals, compute percentage from the
unrounded mean / 4 × 100 and round it separately. Ranking uses rounded means,
descending, with R-I-A-S-E-C tie order; top three generate Holland Code. Profile
band is High at 3, Moderate at 2, otherwise Emerging. Invalid completed scores
or unknown domains raise validation errors. Aggregate-only legacy imports with
no child answers retain their supplied aggregate fields. In-progress answer
saves are not recalculated as completed results.

The validate hook updates the in-memory document without another save. Completion
timestamps, student links, IDs, docstatus and other metadata are not rewritten.
Question-only edits recompute the same mathematical results and retain Holland
Code, ranking and recommendations. Report input hashing also includes wording,
so its raw answer sections regenerate with the new text.

Normal Completed saves invoke the shared service. Native Data Import retains
its existing trigger and notification suppression; migration/install hooks skip
automatic generation. Both assessments must be Completed (docstatus does not
need to be Submitted). Initial API generation and subsequent hook calls reuse
the same fingerprint/report instead of duplicating work.

The fingerprint covers PDF template version, student name/class, assessment
IDs, domain averages and question/domain/score triples. Save timestamps and child
row IDs are excluded. Matching fingerprints reuse the existing PDF; missing
legacy fingerprints and changed content regenerate the same Career Report
record. Student and report current-read locks serialize first creation and
avoid duplicate reports under concurrent generation. The service never saves an
assessment, so there is no recursive assessment/report save loop.

Changed content receives a fingerprint suffix in the PDF filename, giving the
current report a new URL and avoiding stale cached content. Existing PDFs are
retained as historical attachments; a previously downloaded copy cannot change,
but the current Career Report points to its regenerated PDF. An unchanged save
does not regenerate or resend notifications. Report regeneration suppresses
report-ready notifications, while first-generation behavior is preserved.
The PDF layout, descriptive band thresholds and career-stream recommendation
rules are unchanged; they now receive current stored assessment inputs.

Generation runs in the assessment transaction. PDF failures propagate instead
of committing a changed assessment with a stale report. The caller/request must
roll back on error; integration tests verify this. Use normal document saves:
direct SQL or child `db_set` calls bypass Frappe controller hooks.

### MI persistence and answer linkage

`before_insert` mixes only new Not Started/In Progress attempts. Import,
migration, installation and new Completed historical documents retain supplied
order. Existing attempts never run this hook again, so neither resumption nor
completed historical saves reshuffle their children. Frappe Select defaults are
assigned before before_insert, so score presence is not used to distinguish a
new attempt from an import; the lifecycle/status/import guards do that.

Each domain's questions are shuffled with SystemRandom, then randomly ordered
domain rounds interleave them. Round boundaries avoid repeated domains wherever
possible. Balanced current banks have no adjacent same-domain questions. The
algorithm preserves every child object, question text, domain and attached score
exactly once, and persists its new idx with the initial insertion.

`get_mi_assessment` returns saved child order. The website restores and submits
answers by child name; `save_mi_answer` finds the same name, and submission builds
an answer map by name before grouping scores by domain. Neither bank order nor
answer payload order is used for score/question matching. Different new attempts
can receive different orders; the existing one-assessment-per-student uniqueness
rule is preserved. No reseeding or frontend reshuffle occurs on reload.

## Tests and local result

Run from `/home/rutik/frappe-bench`:

```bash
env/bin/python apps/jcnp_management/tests/run_report_sync_local.py
```

Result: **31 tests, 0 failures, 0 errors, 0 skips**. The suite covers:

- Exact supplied RIASEC score vectors, means, percentages and REI; independent
  comparison with the effective submission calculation block and tie thresholds.
- Completed Draft score edits refreshing the same report and PDF, wording-only
  edits updating raw PDF text while preserving results/profile summary, and
  unchanged saves reusing the PDF.
- Generation failure rolling back both assessment changes and report state.
- Randomized mixed MI order with unchanged counts/identities across multiple
  seeded test runs; historical/native imports retaining their order.
- Real MI start/get/save-answer/resume/get/submit/get flow on isolated fixtures;
  reversed answer payload order; exact child IDs, saved answers and correct
  domain calculations retained across refresh and completion.
- Existing native-import regression tests in both MI/RIASEC import orders,
  without duplicate reports or messaging side effects.

Integration fixtures, test attempts and API completion calls are rolled back;
commit and messaging transports are mocked. No historical assessment was
submitted. Integration PDF rendering is real, but file insertion is mocked so
temporary fixture PDFs do not remain on disk.

The selected real local dummy record was verified separately using the actual
PDF attachment writer:

```bash
mkdir -p local-test-data/report-sync-20261012
env/bin/python apps/jcnp_management/tests/verify_selected_report_local.py \
  --report /home/rutik/frappe-bench/local-test-data/report-sync-20261012/local-verification.json
```

That command has already succeeded; choose a new report filename to rerun it.
It is pinned to local s1.com, Student-0006 and the specified assessment, and reads
the confirmed original workbook in `~/Downloads` without changing it.
Career-Report-00004 was refreshed **IES → REI** in place. All six expected
averages match: 3.29, 2.86, 2.57, 2.71, 3.14, 2.00. The real PDF contains REI
and all 42 original question texts. All assessment/student data, other Career
Reports, question fixtures and messaging tables retained their fingerprints.
The next unchanged generation reused the same PDF URL.

Private artifacts: `local-test-data/report-sync-20261012/test-results.log`,
`local-verification.json`, `ui-verification.json`, and
`local-career-report-ui.png`. The JSON includes the old/new report snapshots,
PDF path/hash and verification checks. Report UI checks confirm REI and the
current PDF link. Temporary browser sessions are removed after testing.

### Manual local verification

1. Open `/app/riasec-assessment/RIASEC-RAW-3dfd0332e53b52002f949b50` on
   `http://localhost:8000`. Verify REI and the six expected averages; keep Draft.
2. Open `/app/career-report/Career-Report-00004`; confirm its same student and
   assessment links, REI, and the regenerated PDF's updated results/raw answers.
3. Use the rollback-only runner for score/wording mutation checks rather than
   changing historical records manually. It also verifies fresh MI attempts,
   refresh/resume, score-by-ID submission and unchanged question counts.

## Migration and later production review

The only schema change is the additive Career Report fingerprint field. Locally
only that DocType was synchronized with `frappe.reload_doc`; no global fixture
import or data migration ran. No bulk patch and no historical question reordering
are required. Existing reports without a fingerprint regenerate on the next
normal Completed assessment save or explicit generation call. For reports never
touched again, review and explicitly refresh the intended existing report IDs
before considering a rollout complete; no automatic bulk refresh is included.

Production steps for later review, **not executed**:

1. Review this exact diff independently of the existing unrelated worktree
   changes. Back up production database/files/config and rehearse in isolated
   staging using production schema and disabled outbound communications.
2. Deploy only approved code; run the standard Frappe migration to synchronize
   the new Career Report field, then restart processes/clear metadata caches.
   Do not import fixtures, historical CSVs, or question banks for this fix.
3. Repeat the isolated regression suite in staging, inspect a current generated
   PDF, and verify normal-save validation and permissions with a Completed Draft.
4. Obtain a fresh production report/assessment export and approve an explicit
   refresh allowlist for legacy stale reports. Preserve their assessment data;
   call `generate_and_attach_career_report(student)` for each approved student,
   without submitting any assessment or forcing question changes. Missing
   fingerprints trigger regeneration; both Completed sources are required.
   Suppress outbound notifications during any approved repair operation.
5. Verify report IDs, assessment links, score vectors, wording, recommendations,
   new PDF links and untouched unrelated data before completing that rollout.
   Existing MI attempts keep their order; only subsequently created attempts mix.
6. For rollback, restore approved code and the affected report before-images/PDF
   pointers from audit if needed; the additive hidden fingerprint field can
   remain. Do not overwrite newer legitimate assessments or reorder their rows.

Cloud testing, data correction, report refresh, migration and deployment require
separate later authorization. None were performed in this local implementation.

The subsequent request for cloud correction without a dry-run prerequisite is
handled by `riasec_direct_apply.md`: a separate direct-apply service is now tested
locally. Actual cloud execution still needs deployed code/schema, a fresh backup,
the original workbook on that server and authorized access. The local dummy
script's restrictions have not been removed.

Release-file verification: the committed HEAD plus only the 21 proposed release
files passes 35 local tests with no failures/errors/skips. Unrelated dirty API,
hooks, WhatsApp and assignment files were excluded. Test output is
`local-test-data/report-sync-20261012/release-files-tests.log`; no Git staging,
commit, push or cloud deploy was performed during this verification.
