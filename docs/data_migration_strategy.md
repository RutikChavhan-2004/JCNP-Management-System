# JCNP data migration strategy

## Order of migration

1. Take and verify a database/files backup; freeze legacy writes during the final cutover.
2. Export and clean Students, Parents and Navigators. Use email as the external identity, but retain a legacy ID in the staging file for reconciliation.
3. Import Parent Profiles, Students and Navigator Profiles first; create/link Frappe Users and assign only the matching JCNP role.
4. Import Guardian Consents and Navigator Assignments after all profile links resolve.
5. Dry-run MI/RIASEC result import, fix every rejected row, then queue the real import. Import MI before RIASEC (or vice versa); a Career Report is generated when both completed results exist.
6. Dry-run the credential batch, approve its recipient count, then queue delivery. The job generates a random temporary password immediately before sending it and never stores plaintext.
7. Reconcile source/target counts, missing links, completion counts, generated/failed reports and email logs. Pilot with a small cohort before full cutover.

## Assessment result JSON format

Each row requires `student` (Student ID or email), `assessment_type` (`mi` or `riasec`), `completed_on`, and domain scores. A domain may contain `average` (0–4), `percentage` (0–100), or both; the missing value is derived.

```json
[
  {
    "student": "student@example.com",
    "assessment_type": "mi",
    "completed_on": "2026-08-20 10:30:00",
    "domains": {
      "linguistic": {"average": 3.4},
      "logical_mathematical": {"average": 3.1},
      "spatial": {"average": 2.8},
      "bodily_kinesthetic": {"average": 3.6},
      "musical": {"average": 2.4},
      "interpersonal": {"average": 3.8},
      "intrapersonal": {"average": 3.2},
      "naturalistic": {"average": 3.0}
    }
  }
]
```

## Ad-hoc commands

Always run previews first. Replace the compact sample JSON with the reviewed migration batch.

```bash
bench --site s1.com execute jcnp_management.migration.queue_assessment_result_import --kwargs '{"rows":"[]","dry_run":1}'
bench --site s1.com execute jcnp_management.migration.queue_assessment_result_import --kwargs '{"rows":"[]","dry_run":0,"generate_reports":1}'
bench --site s1.com execute jcnp_management.migration.queue_career_report_generation --kwargs '{"dry_run":1}'
bench --site s1.com execute jcnp_management.migration.queue_career_report_generation --kwargs '{"student_emails":"reviewed.student@example.com","dry_run":0}'
bench --site s1.com execute jcnp_management.migration.queue_migrated_user_credentials --kwargs '{"user_types":"Student,Parent,Navigator","dry_run":1}'
bench --site s1.com execute jcnp_management.migration.queue_migrated_user_credentials --kwargs '{"user_types":"Student,Parent,Navigator","user_emails":"reviewed.student@example.com,reviewed.parent@example.com","dry_run":0}'
```

The non-dry commands enqueue background jobs, so workers must be running. The result importer generates a report as soon as both completed assessments exist. The separate report command covers results loaded through Frappe Data Import or an earlier migration; omit `student_emails` only after reviewing the all-student dry run. Use `force=1` only when existing PDFs must be regenerated.

Credential delivery requires an explicit reviewed email batch, skips users linked to multiple portal profiles, and is idempotent through `JCNP Email Log.reference_id`; successfully sent users are skipped on retries. A failed attempt rotates the password again on retry, so only the successfully emailed password remains usable. For production, a password-reset link is safer than emailing passwords, but this job supports the requested temporary-password migration flow.

## Acceptance checks

- No orphan Student/Parent/Navigator profile links and no duplicate email identities.
- Imported domain averages remain in 0–4 and percentages in 0–100.
- MI and RIASEC completion counts match the source.
- Every student with both completed results has a Generated Career Report or a reviewed Failed record.
- Every credential recipient has exactly one successful migration email log.
- Student, assigned Navigator and Admin can open the result; unrelated users cannot.
