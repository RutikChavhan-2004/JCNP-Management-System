# JCNP WhatsApp integration: implementation and local testing

Implemented on local site `s1.com`, 18 September 2026. Business controls remain at **Admin Dashboard → Settings → Edit in Desk → JCNP Settings**. Existing emails, calendar work, Meta configuration and the `JCNP WhatsApp` account are preserved. No commit or push was made.

## Current readiness

- Existing `frappe_whatsapp` account `JCNP WhatsApp` is reused explicitly for every send.
- Targeted schema sync and dispatcher registration have been applied locally.
- Global switch is **OFF**. No real WhatsApp test messages were sent.
- **0 local WhatsApp Templates** were found for this account. All proposed mappings below are currently missing locally. Whether corresponding templates already exist in Meta is unverified; Meta was not changed or queried by this implementation.
- Activation requires suitable approved templates, event mappings, opted-in recipient numbers, and a running worker/scheduler. Existing incoming/manual outgoing WhatsApp continues independently.

## Fields and access

Removed from JCNP Settings: `whatsapp_phone_number_id`, `whatsapp_access_token`, `whatsapp_api_version`, `whatsapp_language`, `whatsapp_assignment_template`. The targeted installer also removes obsolete JCNP-only Singles and encrypted password entries. It never edits `WhatsApp Account` or its credentials.

Retained/reworked: global `whatsapp_enabled`, `whatsapp_country_code`, `whatsapp_opted_in_numbers`, and the four existing event flags (`whatsapp_parent_consent`, `whatsapp_student_registration`, `whatsapp_login_credentials`, `whatsapp_navigator_assignment`). The credentials flag now means **Account access ready (no password)**.

Added: read-only `whatsapp_account` Link defaulting to `JCNP WhatsApp`, help/section fields, the remaining switches in the matrix, and one Data mapping `wa_template_<event key>` for every event. All newly introduced switches default OFF. Existing values are preserved.

System Manager, JCNP Admin and JCNP Manager can edit business settings and view delivery records. Student, Parent and Navigator cannot edit these settings. JCNP Admin gains settings write access; no permission to read transport credentials is added. “Check WhatsApp Setup” returns only template names, approval statuses and languages. Dashboard summary shows Active/Inactive, account and enabled event count.

## Events, recipients and template matrix

Every row requires global ON **and** its event flag ON. The mapping field contains the exact local **WhatsApp Templates document name**, which can differ from its Meta name. Proposed names are not claims of existing approval.

| Event key / mapping suffix | Setting switch | Proposed Meta template | Recipient / actual trigger |
| --- | --- | --- | --- |
| `registration` | `whatsapp_student_registration` | `jcnp_registration_received` | Student: Interest Registration.mobile_no |
| `consent_request` | `whatsapp_parent_consent` | `jcnp_guardian_consent` | Parent: linked Interest Registration.parent_mobile_no; existing consent token |
| `consent_approved` | `whatsapp_consent_approved` | `jcnp_consent_approved` | Parent: consent Parent Profile.mobile_no |
| `student_account` | `whatsapp_student_account` | `jcnp_user_welcome` | New Student: Student.phone |
| `parent_account` | `whatsapp_parent_account` | `jcnp_user_welcome` | New Parent: Parent Profile.mobile_no |
| `navigator_account` | `whatsapp_navigator_account` | `jcnp_user_welcome` | Newly activated Navigator: Navigator Profile.mobile_number |
| `account_setup` | `whatsapp_login_credentials` | `jcnp_user_welcome` | Student/Parent/Navigator: existing onboarding or explicitly requested migration credentials batch |
| `navigator_assignment` | `whatsapp_navigator_assignment` | `jcnp_navigator_assigned` | Assigned Student + linked Parent + assigned Navigator |
| `mi_completed` | `whatsapp_mi_completed` | `jcnp_assessment_completed` | Assessment Student |
| `riasec_completed` | `whatsapp_riasec_completed` | `jcnp_assessment_completed` | Assessment Student |
| `report_ready` | `whatsapp_report_ready` | `jcnp_career_report_ready` | Report Student, after Generated + report_pdf |
| `session_proposed` | `whatsapp_session_proposed` | `jcnp_session_proposed` | Other party: student proposes → Navigator; navigator proposes → Student |
| `session_confirmed` | `whatsapp_session_confirmed` | `jcnp_session_scheduled` | Other party: student response → Navigator; navigator response/status → Student |
| `session_rescheduled` | `whatsapp_session_rescheduled` | `jcnp_session_rescheduled` | Student + Navigator on the existing replacement session |
| `session_cancelled` | `whatsapp_session_cancelled` | `jcnp_session_cancelled` | Other party on response/status; Student + Navigator on admin cancellation |
| `session_completed` | `whatsapp_session_completed` | `jcnp_session_completed` | Student on navigator completion/log creation |
| `session_log_updated` | `whatsapp_session_log_updated` | `jcnp_session_log_updated` | Navigator edit → Student; Student edit → Navigator; admin edit → both |
| `session_reminder` | `whatsapp_session_reminder` | `jcnp_session_reminder` | Student + Navigator; existing 24-hour / 1-hour reminder job |

Phones after registration come from `Student.phone`, linked `Parent Profile.mobile_no`, and `Navigator Profile.mobile_number`. Ten-digit domestic numbers use the configured country code (default 91); international numbers are normalized. Missing phone/opt-in produces a Skipped delivery. Malformed numbers fail preflight without sending.

Consent request reuses the existing Guardian Consent and its current `/parent-consent?token=...` link. No token or consent is created by this adapter. Expired/used consent links fail preflight. Consent approval is sent only to the existing parent recipient. Onboarding directs users to `/jcnp-login` and existing password/Forgot Password flow; no password or new login token is generated or sent by WhatsApp. If both role-specific and generic account switches are ON, only one account message is queued (role-specific takes priority for new accounts).

MI/RIASEC completion is connected to the real Completed save transition, including the legacy RIASEC completion endpoint. Report-ready uses the existing Generated state with an attached private report; the message links to the authenticated career-profile page, not an exposed file. Assessment/report recipients are students only. Import/bulk report-generation jobs suppress WhatsApp; the explicit credentials migration batch can send an optional password-free account access message.

Session recipients match existing email/in-app routing. Parents are not added to session messages. Rescheduling uses the existing replacement record (`rescheduled_from`); there is no invented Rescheduled status. Completed-log edits have their own switch and use the saved modification timestamp to distinguish real updates. Reminder timing remains in `send_counselling_session_reminders`; the transport dispatcher is not another reminder scheduler.

**NOT WIRED — NO EXISTING BUSINESS TRIGGER:** MI Assessment Assigned and RIASEC Assessment Assigned. The app starts assessments but has no explicit assignment notification workflow. **NOT WIRED — NO EXISTING BUSINESS TRIGGER:** a separate Follow-up Required notification; follow-up fields exist, but no dedicated dispatch/timing event exists. In Progress has no separate WhatsApp switch. This change does not add new business workflows or notify every arbitrary Desk field edit.

## Template contract

Use existing `frappe_whatsapp` template functionality. A System Manager can open **WhatsApp Templates → Sync from Meta** to fetch their existing approved templates. No new Meta templates have been created by this work. If suitable templates do not exist, the account owner must arrange approval separately before enabling their events.

Each mapped template must belong to `JCNP WhatsApp`, have APPROVED status, language code and Meta template name, and exactly these four positional body placeholders:

1. `{{1}}`: recipient name.
2. `{{2}}`: student/account name.
3. `{{3}}`: event description (session date/mode/status or reminder label where relevant).
4. `{{4}}`: existing consent URL or authenticated portal/login URL.

The installed plugin needs four comma-separated `sample_values` to process `body_param`. Use four simple samples without embedded commas. Example body: `Hello {{1}}, JCNP update for {{2}}: {{3}}. Open {{4}}.` Configure each template through the existing plugin; JCNP does not edit template documents. The adapter supports plain text/static text headers and optional static Visit Website buttons. Media, dynamic header placeholders and dynamic/other buttons are rejected before sending. Language comes from the template, credentials from the existing account.

## Delivery, idempotency and failures

`JCNP WhatsApp Delivery` is a small durable outbox: event/reference, recipient profile, template, occurrence, masked phone, state, attempts and resulting WhatsApp Message ID. It provides transactional queueing and duplicate prevention that the existing before-insert transport does not provide. Actual sending, transport records and delivery/read webhooks remain in `frappe_whatsapp`.

A SHA-256 primary key includes event + reference DocType/name + recipient role/profile + template + occurrence. Duplicate hook calls/saves/jobs cannot create a second row for that identity. Assignment identity includes student/navigator; routine edits do not notify. Same-pair reactivation on the same assignment is suppressed. Reminders distinguish 24-hour and 1-hour labels. Report version distinguishes report notifications. Log edits distinguish real saved updates. A changed template is a distinct notification identity, so do not remap an event merely to force a resend.

Rows are committed with the business transaction and enqueued after commit. The existing scheduler periodically recovers Queued rows if the broker was unavailable. Workers lock/claim the row, recheck global/event switches, account, approved template, current phone/opt-in and relevant record eligibility, persist Sending, then insert an outgoing **WhatsApp Message** with the existing account. No direct HTTP or Graph client exists in the JCNP sender.

| State | Meaning / action |
| --- | --- |
| Queued | Waiting for worker; dispatcher can recover it. |
| Sending | Claimed before transport; if stuck after a crash, inspect manually. Never automatically resend. |
| Accepted | Transport returned a message ID; **not proof of delivery**. Use the linked WhatsApp Message for delivery/read status. |
| Skipped | Global/event OFF, missing phone or missing opt-in; no transport call. |
| Failed | Preflight failed; no transport call. Fix configuration/reference before retry. |
| Unknown | Transport or persistence failed after claiming; the external outcome may be uncertain. Check existing transport/Meta logs. Never automatically resend. |

Admins can use **Retry unsent delivery** only for Failed/Skipped rows, with original mapping restored and both switches ON. Accepted/Sending/Unknown cannot use this retry. No automatic ambiguous resend is offered. Business-hook errors are caught behind a savepoint and logged without exception contents; broker failure leaves the durable Queued row. Worker failure happens after the business transaction. Email/document/account/assessment/import actions do not depend on transport success. JCNP delivery records do not store passwords, access tokens or full phone numbers; the existing plugin stores the actual outbound message and consent link as needed for transport.

## Exact local apply/cache commands

These schema/cache actions were already applied on `s1.com`. For another checkout/site, use the same targeted installer, replacing the site name:

```bash
cd /home/rutik/frappe-bench
bench --site s1.com execute jcnp_management.services.setup_whatsapp.execute
bench --site s1.com clear-cache
```

For this change, the targeted installer replaces a full `bench migrate`: this repository's existing `after_migrate` registration hook rewrites an email template. Avoid invoking that unrelated hook just to install WhatsApp controls. The installer reloads only JCNP Settings and JCNP WhatsApp Delivery, removes obsolete JCNP-only values, and synchronizes scheduler jobs. It is safe to repeat.

Restart the local `bench start` process from its terminal if it was already running, then start it again with `bench start`; reload the browser with Ctrl+Shift+R. For a production process manager, use its normal worker restart procedure. A frontend asset rebuild is not required; generated student assets were not modified for WhatsApp.

## Exact manual end-to-end tests

Use test profiles and numbers whose owners agreed to receive the messages. Ordinary test business actions still send their existing emails.

1. Log in as a JCNP administrator. Open Admin Dashboard → Settings → Edit in Desk. Confirm account `JCNP WhatsApp`; no Meta credential fields. Click Check WhatsApp Setup. With the current local state it reports no templates. A System Manager must sync suitable approved templates using the existing plugin before a real send can pass validation.
2. Add your test Student/Parent/Navigator phone numbers to **Opted-in WhatsApp Numbers**, one per line with country code. Use the actual profile phone fields above. Map the selected event to the exact approved local template document name. Keep unrelated events OFF.
3. **Global OFF:** create a new test navigator assignment. Verify the existing Student/Parent/Navigator email queues continue, but no JCNP WhatsApp delivery is created.
4. **Global ON, assignment event OFF:** repeat on a different test assignment. Expected: normal emails, no WhatsApp delivery.
5. **Global ON, assignment event ON:** make a fresh test assignment. Expected: three delivery rows for the actual linked recipients, then Accepted with WhatsApp Message links if transport succeeds. Confirm receipt on the test devices and plugin delivery/read status. Save an unrelated field or refresh: no additional assignment delivery.
6. **Consent:** enable registration/consent-request events and create a fresh interest registration with your test phones. Confirm existing student/parent emails, one existing Guardian Consent record/token, Student registration and Parent consent deliveries. The WhatsApp consent link must match the existing email link. Approve through that link with consent-approved/account events enabled: Parent confirmation plus applicable Student/Parent account-access notices, no passwords. Reusing the link must not send again.
7. **Navigator onboarding:** enable Navigator account-created (and optionally account-access) and register a fresh test navigator. Existing onboarding email continues; one password-free account notification is queued. Routine profile saves do not repeat it.
8. **Assessments/report:** enable MI/RIASEC completion/report-ready for a test student. Complete real assessments through the existing UI. Completion messages go only to that student. Report-ready is queued only when the existing generator saves Generated plus a PDF. Opening/refetching completed results does not repeat a delivery for that assessment/report version.
9. **Sessions:** enable needed session flags. Propose as Student (Navigator notified); propose as Navigator (Student notified); accept/decline (other party); reschedule (both); admin-cancel (both); complete as Navigator (Student); edit a completed log (existing other party, or both for admin edit). Confirm no duplicate business session was created beyond the app's normal reschedule replacement.
10. **Reminders:** use a fresh Confirmed/Scheduled test session within 24 hours, or within one hour, with the existing reminder flag unset. Let the existing hourly scheduler run. Check both party deliveries. Running it again must not repeat the same reminder. If testing manually, this existing command also sends the normal reminder emails: `bench --site s1.com execute jcnp_management.api.send_counselling_session_reminders`. Do not clear reminder flags on production sessions.
11. **Failure paths:** remove one test opt-in number and trigger a fresh event: that recipient is Skipped while emails/other recipients continue. Restore opt-in and use Retry unsent delivery if appropriate. An unapproved/missing template prevents settings activation or fails preflight if configuration changed afterward. Do not deliberately alter the working account/token to simulate API failure; transport failure is covered by mocked automated tests.
12. **Disable:** turn global OFF and save. New JCNP WhatsApp deliveries stop; pending workers recheck and skip. An already claimed/in-flight external send cannot be recalled. Confirm emails still work and existing incoming/manual WhatsApp continues.

Worker troubleshooting: Queued with no movement means check the local worker/scheduler processes. Failed means review template name/approval/shape, account status, reference and phone. Unknown/Sending requires manual transport review, not blind retry. A phone cannot open a laptop-only `localhost` URL; use the existing site's externally reachable URL when testing consent/portal links from a phone. No site URL/network exposure was changed by this implementation.

## Disable / undo

The reversible operational undo is **JCNP Settings → WhatsApp Enabled OFF → Save**. This stops JCNP business notifications while retaining emails, calendar, existing account, webhook and manual WhatsApp. Event switches let you disable individual events instead. Delivery history remains for audit; already sent messages cannot be unsent. Turning ON later does not backfill historical events. Skipped rows need an explicit safe retry; previously Queued rows can resume if enabled before they were skipped.

For a later code removal, disable first and remove only the WhatsApp integration files/call sites listed below in a reviewed patch. Do not run `git reset --hard` or restore the whole working tree: it contains earlier calendar/assignment work. Do not delete the `frappe_whatsapp` app/account or email templates. No destructive uninstall or automatic deletion of delivery history is included.

## Changed/new files and preserved work

Changed for this implementation (some already had working-tree edits):

- `jcnp_management/api.py`: small calls at existing registration/consent/session/legacy-assessment events; admin settings summary.
- `jcnp_management/hooks.py`: assessment/report on_update hooks and transport dispatcher; earlier migration/calendar changes retained.
- `jcnp_management/migration.py`: suppress assessment/report import notifications; optional password-free credentials-batch adapter.
- `jcnp_management/jcnp_management/doctype/navigator_profile/navigator_profile.py`: existing activation adapter.
- `jcnp_management/jcnp_management/doctype/jcnp_settings/jcnp_settings.{json,py,js}`: switches, mappings, validation, admin tools; duplicate configuration removed.
- `jcnp_management/www/admin-dashboard/index.js`: settings account/event summary only.
- `jcnp_management/services/whatsapp.py`: refactored existing untracked direct sender into account/plugin adapter and durable dispatch.
- `jcnp_management/services/assignment_notifications.py`: changed only the WhatsApp tail; assignment email bodies/rendering unchanged.
- `jcnp_management/tests/test_assignment_calendar_whatsapp.py`: replaced old direct-API tests with plugin transport/opt-in tests; assignment/calendar assertions preserved.
- `docs/whatsapp-local-setup.md`: replaced obsolete direct-API instructions with this report.

New in this implementation:

- `jcnp_management/services/communication_events.py`.
- `jcnp_management/services/setup_whatsapp.py`.
- `jcnp_management/jcnp_management/doctype/jcnp_whatsapp_delivery/{__init__.py,jcnp_whatsapp_delivery.py,jcnp_whatsapp_delivery.json,jcnp_whatsapp_delivery.js}`.
- `jcnp_management/tests/test_whatsapp_events.py`.

Earlier working changes preserved without further WhatsApp edits: `portal_auth.py`, `services/session_calendar.py`, Navigation Session calendar JS, Navigator Assignment controller, Parent Dashboard JS, Navigator Dashboard JS, student Vue source/generated JS/map, and portal-auth tests. MI assessment CSS was not changed. Git still shows those prior changes; they are not all part of this WhatsApp implementation.

## Verification report

Automated, with no network sends:

```bash
cd /home/rutik/frappe-bench/apps/jcnp_management
/home/rutik/frappe-bench/env/bin/python -m unittest discover -s jcnp_management/tests -p 'test_*.py'
node --test tests/student_sidebar.test.cjs
node --check jcnp_management/jcnp_management/doctype/jcnp_settings/jcnp_settings.js
node --check jcnp_management/jcnp_management/doctype/jcnp_whatsapp_delivery/jcnp_whatsapp_delivery.js
node --check jcnp_management/www/admin-dashboard/index.js
git diff --check
```

Results at implementation time: all canonical package Python tests and the Node sidebar test passed. JS syntax checks, Python compilation and diff whitespace checks passed. The canonical suite includes the portal-auth and assignment/calendar/WhatsApp coverage.

Added checks cover global/event combinations, phone/opt-in, actual recipient fields, consent reuse, onboarding deduplication/no password payload, MI/RIASEC completion, generated report condition, assignment recipients, session routing, reminders, durable duplicate identity, after-commit queueing, import suppression, worker/API failure, account reuse, approved template structure, no credential fields/direct Graph transport, and retry restrictions/identity.

Local database/runtime checks also passed: real deterministic outbox insert + duplicate suppression + rollback; deferred enqueue; student/parent/navigator settings-write denial; installed frappe_whatsapp's four-parameter template builder with mocked transport. No JCNP Admin/Manager test users existed locally, so their grants were checked in DocType metadata rather than by logging in as those users. Administrator applied the schema successfully.

Before/after database fingerprints matched for **all Email Templates, the JCNP WhatsApp account, its encrypted account credentials, and all WhatsApp Templates**. Global switch stayed OFF, no test outbox rows remained, and no real outgoing test message was sent. Live Meta acceptance/delivery and browser end-to-end event journeys remain the manual tests above, pending approved template mappings and activation.
