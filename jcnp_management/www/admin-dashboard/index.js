(function () {
    "use strict";

    let data = null;
    let navigatorTab = "active";
    let assessmentTab = "mi";

    function escapeHtml(value) {
        const node = document.createElement("div");
        node.textContent = value == null ? "" : String(value);
        return node.innerHTML;
    }

    function formatDate(value) {
        if (!value) return "—";
        const date = new Date(String(value).replace(" ", "T"));
        return Number.isNaN(date.getTime()) ? escapeHtml(value) : date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
    }

    function slug(value) {
        return String(value || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
    }

    function fullName(person, firstField, lastField, fallback) {
        return [person && person[firstField], person && person[lastField]].filter(Boolean).join(" ").trim() || fallback || "—";
    }

    function head(crumb, title, subtitle) {
        const notificationCount = (data && data.notifications || []).length;
        return `<div class="a-page-head"><div><div class="a-crumb">${escapeHtml(crumb)}</div><h1 class="a-title">${escapeHtml(title)}</h1><p class="a-subtitle">${escapeHtml(subtitle)}</p></div><div class="a-page-actions"><button class="a-btn" data-open-calendar>Calendar</button><button class="a-btn" data-open-notifications>Notifications${notificationCount ? ` (${notificationCount})` : ""}</button></div></div>`;
    }

    function pill(value, display) {
        return `<span class="a-pill ${escapeHtml(slug(value))}">${escapeHtml(display || value || "—")}</span>`;
    }

    function assessmentPill(status) {
        return pill(status === "Completed" ? "done" : status, status || "Not Started");
    }

    function assessmentResultButton(student, type, assessment, compact) {
        const status = (assessment || {}).assessment_status || "Not Started";
        if (status !== "Completed") return assessmentPill(status);
        return `<button type="button" class="a-btn${compact ? " compact" : ""}" data-assessment-result data-student="${escapeHtml(student)}" data-assessment-type="${escapeHtml(type)}">${compact ? (type === "mi" ? "MI result" : "RIASEC result") : "View result"}</button>`;
    }

    function docLink(doctype, name, label) {
        if (!name) return escapeHtml(label || "—");
        return `<a class="a-record-link" href="/app/${encodeURIComponent(doctype)}/${encodeURIComponent(name)}">${escapeHtml(label || name)}</a>`;
    }

    function table(headers, rows, emptyText, statusColumn) {
        if (!rows.length) return `<div class="a-card"><div class="a-empty">${escapeHtml(emptyText || "No records found.")}</div></div>`;
        const statusFilter = Number.isInteger(statusColumn) ? '<select class="a-search" data-table-status aria-label="Filter by status"><option value="">All statuses</option><option>Proposed</option><option>Confirmed</option><option>Scheduled</option><option>In Progress</option><option>Completed</option><option>Cancelled</option></select>' : "";
        return `<div class="a-table-group"><div class="a-table-tools">${statusFilter}<input type="search" class="a-search" data-table-search placeholder="Search records…" aria-label="Search records"></div><div class="a-card a-table-wrap"><table class="a-table"><thead><tr>${headers.map(function (header) { return `<th>${escapeHtml(header)}</th>`; }).join("")}</tr></thead><tbody>${rows.map(function (row) { const status = Number.isInteger(statusColumn) ? String(row[statusColumn] || "").replace(/<[^>]*>/g, "").trim().toLowerCase() : ""; return `<tr data-status="${escapeHtml(status)}">${row.map(function (cell) { return `<td>${cell}</td>`; }).join("")}</tr>`; }).join("")}</tbody></table></div></div>`;
    }

    function renderHome() {
        const c = data.counts || {};
        const recent = (data.sessions || []).slice(0, 8).map(function (session) {
            return [
                docLink("navigator-profile", session.navigator, session.navigator_name || session.navigator || "—"),
                docLink("student", session.student, session.student_name || session.student || "—"),
                docLink("navigation-session", session.name, formatDate(session.session_date)),
                pill(session.status),
            ];
        });
        return head("Programme", "Programme dashboard", "A live snapshot of JCNP — enrolment, testing progress, and what needs action today.")
            + `<div class="a-grid3"><button type="button" class="a-number a-clickable" data-go="students"><label>Students enrolled</label><strong>${c.students || 0}</strong><small>Open Student Register</small></button><button type="button" class="a-number a-clickable" data-go="assessments"><label>Both tests done</label><strong>${c.both_tests_done || 0}</strong><small>Open Assessments · ${c.students || 0} enrolled</small></button><button type="button" class="a-number a-clickable" data-go="sessions"><label>Sessions held</label><strong>${c.sessions || 0}</strong><small>Open Counselling Sessions</small></button></div>`
            + `<section class="a-section"><div class="a-section-title">Needs attention</div><div class="a-shortcuts"><button class="a-shortcut" data-go="assignments"><span class="a-shortcut-icon">⚑</span><span><strong>${c.awaiting_assignment || 0}</strong><small>Awaiting assignment</small></span></button><button class="a-shortcut" data-go="students"><span class="a-shortcut-icon">▤</span><span><strong>${c.tests_pending || 0}</strong><small>Tests pending</small></span></button><button class="a-shortcut" data-go="navigators"><span class="a-shortcut-icon">✓</span><span><strong>${c.navigator_applications || 0}</strong><small>Navigator applications</small></span></button></div></section>`
            + `<section class="a-section"><div class="a-section-title">Recent activity</div>${table(["Navigator", "Student", "Date", "Status"], recent, "No counselling sessions have been logged yet.")}</section>`;
    }

    function renderStudents() {
        const rows = (data.students || []).map(function (row) {
            const student = row.student || {};
            const navigator = row.navigator || {};
            return [
                docLink("student", student.name, student.full_name || student.name),
                escapeHtml(student.class ? `Class ${student.class}` : "—"),
                assessmentResultButton(student.name, "mi", row.mi, true),
                assessmentResultButton(student.name, "riasec", row.riasec, true),
                escapeHtml(fullName(navigator, "navigator_name", "navigator_last_name", "Unassigned")),
            ];
        });
        return head("Student Register", "Student register", "Every student enrolled in the programme.") + `<section class="a-section">${table(["Student", "Class", "MI", "RIASEC", "Navigator"], rows, "No students are enrolled.")}</section>`;
    }

    function renderParents() {
        const students = data.students || [];
        const rows = (data.parents || []).map(function (parent) {
            const children = students.filter(function (row) { return row.student.parent_profile === parent.name; }).map(function (row) { return row.student.full_name; });
            const relevantConsent = (data.consents || []).find(function (consent) { return consent.parent_profile === parent.name; });
            return [
                docLink("parent-profile", parent.name, fullName(parent, "first_name", "last_name", parent.name)),
                escapeHtml(children.join(", ") || "—"),
                relevantConsent ? pill(relevantConsent.consent_status) : pill("Pending"),
                escapeHtml(parent.email || "—"),
            ];
        });
        return head("Parents", "Parent profiles", "Guardian accounts linked to enrolled students.") + `<section class="a-section">${table(["Parent", "Student", "Consent", "Email"], rows, "No parent profiles found.")}</section>`;
    }

    function renderNavigators() {
        const navigators = data.navigators || [];
        const active = navigators.filter(function (nav) { return nav.status === "Active" || Number(nav.active); });
        const applications = navigators.filter(function (nav) { return nav.status === "Applied" || nav.status === "Under Review"; });
        const list = navigatorTab === "active" ? active : applications;
        const rows = list.map(function (nav) {
            const name = fullName(nav, "navigator_name", "navigator_last_name", nav.name);
            const actions = navigatorTab === "applications"
                ? `<a class="a-btn" href="/app/navigator-profile/${encodeURIComponent(nav.name)}">Review</a> <button class="a-btn primary" data-approve-navigator="${escapeHtml(nav.name)}">Approve</button>`
                : `<a class="a-btn" href="/app/navigator-profile/${encodeURIComponent(nav.name)}">View</a>`;
            return [
                docLink("navigator-profile", nav.name, name),
                escapeHtml(nav.assigned_students || 0),
                escapeHtml(nav.hours_per_month ? `${nav.hours_per_month} hours/month` : "—"),
                escapeHtml(nav.city || "—"),
                pill(nav.status || (nav.active ? "Active" : "Applied")),
                actions,
            ];
        });
        return head("Navigators", "Navigators", "Volunteers guiding students through their results.")
            + `<div class="a-tabs"><button class="a-tab ${navigatorTab === "active" ? "active" : ""}" data-nav-tab="active">Active (${active.length})</button><button class="a-tab ${navigatorTab === "applications" ? "active" : ""}" data-nav-tab="applications">Applications (${applications.length})</button></div>`
            + table(["Navigator", "Assigned", "Capacity", "City", "Status", "Action"], rows, navigatorTab === "active" ? "No active navigators found." : "No pending navigator applications.");
    }

    function renderAssessments() {
        const rows = (data.students || []).map(function (row) {
            const assessment = assessmentTab === "mi" ? row.mi || {} : row.riasec || {};
            const result = assessmentTab === "mi" ? assessment.top_mi_domain : assessment.holland_code;
            const status = assessmentPill(assessment.assessment_status);
            return [
                docLink("student", row.student.name, row.student.full_name || row.student.name),
                escapeHtml(row.student.class ? `Class ${row.student.class}` : "—"),
                status,
                assessment.assessment_status === "Completed" ? `${result ? `<strong>${escapeHtml(result)}</strong> ` : ""}${assessmentResultButton(row.student.name, assessmentTab, assessment)}` : "—",
                formatDate(assessment.completed_on),
            ];
        });
        return head("Assessments", "Assessments", "MI and RIASEC completion across all students.")
            + `<div class="a-tabs"><button class="a-tab ${assessmentTab === "mi" ? "active" : ""}" data-assessment-tab="mi">MI Results</button><button class="a-tab ${assessmentTab === "riasec" ? "active" : ""}" data-assessment-tab="riasec">RIASEC Results</button></div>`
            + (assessmentTab === "riasec" && document.getElementById("admin-portal").dataset.correctionAllowed === "1" ? '<div class="a-note"><button type="button" class="a-btn primary" data-correct-riasec>Correct historical RIASEC</button><span> Upload the original Excel and select matching assessments.</span></div>' : "")
            + table(["Student", "Class", "Status", "Result", "Completed"], rows, "No assessment records found.");
    }

    function renderReports() {
        const rows = (data.students || []).filter(function (row) { return row.report; }).map(function (row) {
            const report = row.report || {};
            const navigator = row.navigator || {};
            return [
                docLink("student", row.student.name, row.student.full_name || row.student.name),
                `<strong>${escapeHtml(report.holland_code || (row.riasec || {}).holland_code || "—")}</strong>`,
                escapeHtml(fullName(navigator, "navigator_name", "navigator_last_name", "Unassigned")),
                `${docLink("career-report", report.name, "View details")} <a class="a-btn" href="${escapeHtml(report.report_pdf || `/printview?doctype=Career%20Report&name=${encodeURIComponent(report.name)}&format=Standard&no_letterhead=0`)}" target="_blank" rel="noopener">↓ PDF</a>`,
            ];
        });
        return head("Career Reports", "Career reports", "Reports are generated automatically after both assessments are completed.") + `<section class="a-section">${table(["Student", "Holland code", "Navigator", "Action"], rows, "No career reports have been generated yet.")}</section>`;
    }

    function openRiasecCorrection() {
        const api = "jcnp_management.services.riasec_correction_admin.";
        let records = [], busy = false;
        const dialog = new frappe.ui.Dialog({
            title: "Correct historical RIASEC", size: "extra-large",
            // Website portals need no Desk form-control bundle for this workflow.
            fields: [],
            primary_action_label: "Apply selected corrections",
            primary_action: function () {
                if (busy) return;
                const selected = Array.from(body.querySelectorAll("[data-correction-select]:checked"))
                    .map(input => records[Number(input.dataset.correctionSelect)]).filter(row => row && row.token);
                if (!selected.length) return frappe.msgprint("Select at least one matching assessment.");
                frappe.confirm(`Apply original questions and scores to ${selected.length} selected assessment(s) and refresh their available Career Reports?`, async function () {
                    busy = true;
                    setBusy(true);
                    dialog.get_primary_btn().prop("disabled", true);
                    let applied = 0;
                    for (const row of selected) {
                        progress.textContent = `Applying ${applied + 1} of ${selected.length}…`;
                        const resultCell = body.querySelector(`[data-correction-result="${records.indexOf(row)}"]`);
                        try {
                            const response = await frappe.call({ method: api + "apply_correction", type: "POST", args: { token: row.token } });
                            const result = response.message;
                            if (!result || !result.success) throw new Error("Correction did not complete");
                            resultCell.innerHTML = `${pill("done", "Applied")} ${escapeHtml(result.holland_code)} <a href="${escapeHtml(result.audit_url)}" target="_blank" rel="noopener">Download audit</a>`;
                            const input = body.querySelector(`[data-correction-select="${records.indexOf(row)}"]`);
                            input.checked = false; input.disabled = true; row.token = null;
                            applied += 1;
                        } catch (error) {
                            resultCell.textContent = "Stopped. Match again and review the error before retrying.";
                            progress.textContent = `${applied} applied; stopped at ${row.assessment}. Earlier successful corrections remain saved.`;
                            busy = false; setBusy(false); dialog.get_primary_btn().prop("disabled", false);
                            loadDashboard("assessments");
                            return;
                        }
                    }
                    progress.textContent = `${applied} assessment(s) corrected. Current Career Report PDFs have been refreshed where both assessments are Completed.`;
                    busy = false; setBusy(false); dialog.get_primary_btn().prop("disabled", false);
                    loadDashboard("assessments");
                });
            },
        });
        const body = document.createElement("div");
        dialog.$body.append(body);
        body.innerHTML = '<p>Choose the unchanged original workbook. Only exact student and completion-time matches can be selected. Take a fresh site backup before applying corrections.</p><input type="file" accept=".xlsx" data-correction-file aria-label="Original Excel workbook"><button type="button" class="a-btn primary" data-correction-upload>Upload and match</button><p data-correction-progress role="status"></p><div class="a-correction-records" data-correction-records></div>';
        const progress = body.querySelector("[data-correction-progress]");
        function setBusy(value) {
            body.querySelector("[data-correction-upload]").disabled = value;
            body.querySelector("[data-correction-file]").disabled = value;
            body.querySelectorAll("[data-correction-select],[data-correction-all]").forEach(input => { input.disabled = value || !records[Number(input.dataset.correctionSelect)]?.token && !input.hasAttribute("data-correction-all"); });
        }
        body.querySelector("[data-correction-upload]").addEventListener("click", async function () {
            if (busy) return;
            const file = body.querySelector("[data-correction-file]").files[0];
            if (!file) return frappe.msgprint("Choose the original .xlsx workbook.");
            records = [];
            body.querySelector("[data-correction-records]").innerHTML = "";
            busy = true; setBusy(true); dialog.get_primary_btn().prop("disabled", true);
            progress.textContent = "Uploading privately and matching existing assessments…";
            const form = new FormData(); form.append("file", file);
            try {
                const response = await fetch("/api/method/" + api + "upload_workbook", {
                    method: "POST", credentials: "same-origin", headers: { "X-Frappe-CSRF-Token": frappe.csrf_token }, body: form,
                });
                const payload = await response.json();
                if (!response.ok || !payload.message) {
                    let message = "Workbook could not be matched. Check its original columns, answers and your admin permissions.";
                    try { message = JSON.parse(JSON.parse(payload._server_messages)[0]).message || message; } catch (ignored) { /* Keep the readable fallback. */ }
                    throw new Error(message);
                }
                records = payload.message.records || [];
                body.querySelector("[data-correction-records]").innerHTML = '<label><input type="checkbox" data-correction-all> Select all eligible records</label>' + table(
                    ["Select", "Student", "Assessment", "Completed", "Current → Excel", "Result"], records.map((row, rowIndex) => [
                        row.token ? `<input type="checkbox" data-correction-select="${rowIndex}" aria-label="Select ${escapeHtml(row.assessment)}">` : "—",
                        escapeHtml(`${row.student_name} (${row.student})`),
                        docLink("riasec-assessment", row.assessment, row.assessment),
                        escapeHtml(row.completed_on || "—"), escapeHtml(`${row.current_code || "—"} → ${row.expected_code || "—"}`),
                        `<span data-correction-result="${rowIndex}">${pill(row.token ? "ready" : "pending", row.status === "already_correct" ? "Already matches" : row.token ? "Ready" : "Blocked")} ${escapeHtml(row.reason)}${row.token ? `<details><summary>View original 42 pairs (Excel row ${escapeHtml(row.excel_row)})</summary>${row.items.map(item => `<div style="white-space:normal">${escapeHtml(item.domain)} · ${escapeHtml(item.question)} · <strong>${escapeHtml(item.score)}/4</strong></div>`).join("")}</details>` : ""}</span>`,
                    ]), "No RIASEC assessments found.");
                body.querySelector("[data-correction-all]").addEventListener("change", function () {
                    body.querySelectorAll("[data-correction-select]").forEach(input => { if (!input.disabled) input.checked = this.checked; });
                });
                progress.textContent = `${payload.message.file_name}: ${payload.message.eligible} eligible assessment(s). Blocked records will not be changed. Uploading and matching have not changed any answers.`;
            } catch (error) {
                progress.textContent = error.message;
            } finally {
                busy = false; setBusy(false); dialog.get_primary_btn().prop("disabled", !records.some(row => row.token));
            }
        });
        dialog.show();
    }

    function activeNavigatorOptions() {
        return (data.navigators || []).filter(function (nav) { return nav.status === "Active" || Number(nav.active); }).map(function (nav) {
            return `<option value="${escapeHtml(nav.name)}">${escapeHtml(fullName(nav, "navigator_name", "navigator_last_name", nav.name))}</option>`;
        }).join("");
    }

    function renderAssignments() {
        const assigned = (data.students || []).filter(function (row) {
            return row.assignment;
        });
        const waiting = (data.students || []).filter(function (row) {
            return (row.mi || {}).assessment_status === "Completed" && (row.riasec || {}).assessment_status === "Completed" && !row.assignment;
        });
        const assignedRows = assigned.map(function (row) {
            const navigator = row.navigator || {};
            return [
                docLink("student", row.student.name, row.student.full_name || row.student.name),
                docLink("navigator-profile", navigator.name, fullName(navigator, "navigator_name", "navigator_last_name", navigator.name)),
                formatDate(row.assignment.assigned_on),
                pill(row.assignment.assignment_status || "Assigned"),
                `<button class="a-btn" data-cancel-assignment="${escapeHtml(row.assignment.name)}" data-student-name="${escapeHtml(row.student.full_name || row.student.name)}">Cancel</button>`,
            ];
        });
        const waitingRows = waiting.map(function (row) {
            return [
                docLink("student", row.student.name, row.student.full_name || row.student.name),
                escapeHtml(row.student.class ? `Class ${row.student.class}` : "—"),
                `<strong>${escapeHtml((row.riasec || {}).holland_code || "—")}</strong>`,
                `<select class="a-select" data-nav-for="${escapeHtml(row.student.name)}"><option value="">Choose navigator…</option>${activeNavigatorOptions()}</select> <button class="a-btn primary" data-assign="${escapeHtml(row.student.name)}">Assign</button>`,
            ];
        });
        return head("Assignments", "Navigator assignments", "Assign, review, or cancel a student's current Navigator assignment.")
            + `<section class="a-section"><div class="a-section-title">Current assignments</div>${table(["Student", "Navigator", "Assigned", "Status", "Action"], assignedRows, "No active Navigator assignments.")}</section>`
            + `<section class="a-section"><div class="a-section-title">Awaiting assignment</div>${table(["Student", "Class", "Holland code", "Assign to"], waitingRows, "Every assessment-ready student has a Navigator assigned.")}</section>`;
    }

    function renderSessions() {
        const rows = (data.sessions || []).map(function (session) {
            const canCancel = ["Proposed", "Confirmed", "Scheduled", "In Progress"].includes(session.status);
            const action = session.status === "Completed"
                ? `<button class="a-btn" data-edit-session-log="${escapeHtml(session.name)}">Edit log</button>`
                : canCancel
                ? `<button class="a-btn" data-reschedule-session="${escapeHtml(session.name)}">Reschedule</button> <button class="a-btn danger" data-cancel-session="${escapeHtml(session.name)}" data-session-student="${escapeHtml(session.student_name || session.student || "this student")}">Cancel</button>`
                : "—";
            return [docLink("navigator-profile", session.navigator, session.navigator_name || session.navigator), docLink("student", session.student, session.student_name || session.student), docLink("navigation-session", session.name, formatDate(session.session_date)), escapeHtml(session.session_mode || "—"), pill(session.status), action];
        });
        return head("Counselling Sessions", "Counselling sessions", "Every session logged by a navigator.") + `<section class="a-section">${table(["Navigator", "Student", "Date", "Mode", "Status", "Action"], rows, "No counselling sessions found.", 4)}</section>`;
    }

    function renderConsent() {
        const rows = (data.consents || []).map(function (consent) {
            return [docLink("student", consent.student, consent.student_name || consent.student), docLink("parent-profile", consent.parent_profile, consent.parent_name || consent.parent_profile), docLink("guardian-consent", consent.name, consent.consent_status || "View"), formatDate(consent.consent_date || consent.consented_on), escapeHtml(consent.consent_version || "—")];
        });
        return head("Consent Register", "Consent register", "Guardian consent status for enrolled students.") + `<section class="a-section">${table(["Student", "Parent / Guardian", "Status", "Date", "Version"], rows, "No consent records found.")}</section>`;
    }

    function funnelRow(label, count, total) {
        const percentage = total ? Math.round(count / total * 100) : 0;
        return `<div class="a-funnel-row"><div class="a-funnel-top"><span>${escapeHtml(label)}</span><strong>${count}</strong></div><div class="a-track"><i style="width:${percentage}%"></i></div></div>`;
    }

    function renderAnalytics() {
        const students = data.students || [];
        const total = students.length;
        const mi = students.filter(function (row) { return (row.mi || {}).assessment_status === "Completed"; }).length;
        const riasec = students.filter(function (row) { return (row.riasec || {}).assessment_status === "Completed"; }).length;
        const assigned = students.filter(function (row) { return row.assignment; }).length;
        const navRows = (data.navigators || []).filter(function (nav) { return nav.status === "Active" || Number(nav.active); }).map(function (nav) {
            return [escapeHtml(fullName(nav, "navigator_name", "navigator_last_name", nav.name)), escapeHtml(nav.assigned_students || 0), escapeHtml(nav.hours_per_month ? `${nav.hours_per_month} hours/month` : "—"), pill(nav.status || "Active")];
        });
        const emailRows = (data.email_logs || []).map(function (log) { return [escapeHtml(log.email_type || "—"), escapeHtml(log.recipient_email || "—"), pill(log.status), formatDate(log.sent_on || log.creation)]; });
        return head("Reports", "Reports & analytics", "Programme-wide numbers for the coordinator.")
            + `<section class="a-section"><div class="a-card"><div class="a-card-head">Completion funnel</div><div class="a-card-body">${funnelRow("Registered", total, total)}${funnelRow("MI complete", mi, total)}${funnelRow("RIASEC complete", riasec, total)}${funnelRow("Navigator assigned", assigned, total)}</div></div></section>`
            + `<section class="a-section"><div class="a-card-head">Navigator load</div>${table(["Navigator", "Assigned", "Capacity", "Status"], navRows, "No active navigators.")}</section>`
            + `<section class="a-section"><div class="a-card-head">Email log · most recent</div>${table(["Type", "Recipient", "Status", "Sent"], emailRows, "No JCNP email log entries.")}</section>`;
    }

    function renderSettings() {
        const s = data.settings || {};
        return head("Settings", "Programme settings", "Configuration for the whole programme.") + `<section class="a-section"><div class="a-card"><div class="a-card-head">Programme details<a class="a-btn" style="margin-left:auto" href="/desk/jcnp-settings">Edit in Desk</a></div><div class="a-card-body"><dl class="a-kv"><dt>Programme name</dt><dd>${escapeHtml(s.programme_name || "Jain Career Navigation Programme")}</dd><dt>Programme email</dt><dd>${escapeHtml(s.programme_email || "—")}</dd><dt>Admin email</dt><dd>${escapeHtml(s.admin_email || "—")}</dd><dt>Site URL</dt><dd>${escapeHtml(s.site_url || "—")}</dd><dt>Consent version</dt><dd>${escapeHtml(s.consent_version || "—")}</dd><dt>WhatsApp</dt><dd>${pill(Number(s.whatsapp_enabled) ? "Active" : "Inactive")}</dd><dt>WhatsApp Account</dt><dd>${escapeHtml(s.whatsapp_account || "JCNP WhatsApp")}</dd><dt>Enabled WhatsApp Events</dt><dd>${Number(s.whatsapp_event_count || 0)}</dd><dt>Parent OTP</dt><dd>${pill(Number(s.parent_mobile_otp_enabled) ? "Active" : "Inactive")}</dd><dt>Student login</dt><dd>${pill(Number(s.student_login_enabled) ? "Active" : "Inactive")}</dd></dl></div></div></section>`;
    }

    const views = { home: renderHome, students: renderStudents, parents: renderParents, navigators: renderNavigators, assessments: renderAssessments, reports: renderReports, assignments: renderAssignments, sessions: renderSessions, consent: renderConsent, analytics: renderAnalytics, settings: renderSettings };

    function showView(view) {
        const selected = views[view] ? view : "home";
        document.querySelectorAll("[data-view]").forEach(function (button) {
            const isActive = button.dataset.view === selected;
            button.classList.toggle("active", isActive);
            if (isActive) button.setAttribute("aria-current", "page");
            else button.removeAttribute("aria-current");
        });
        document.getElementById("a-content").innerHTML = views[selected]();
        if (window.location.hash !== `#${selected}`) {
            history.replaceState(null, "", `#${selected}`);
            window.dispatchEvent(new HashChangeEvent("hashchange"));
        }
        window.scrollTo({ top: 0, behavior: "auto" });
    }

    function renderShell() {
        const counts = data.counts || {};
        document.getElementById("a-student-count").textContent = counts.students || 0;
        document.getElementById("a-waiting-count").textContent = counts.awaiting_assignment || 0;
        showView(window.location.hash.slice(1) || "home");
    }

    function showError(error) {
        console.error("Admin dashboard error:", error);
        document.getElementById("a-content").innerHTML = '<div class="a-error"><strong>Unable to load admin dashboard.</strong><p>Please try again or check your JCNP Admin role.</p><button type="button" class="a-btn" data-retry-dashboard>Try again</button></div>';
    }

    function loadDashboard(view) {
        frappe.call({
            method: "jcnp_management.api.get_admin_dashboard",
            callback: function (response) {
                if (!response.message || response.message.success === false) return showError("No data returned");
                data = response.message;
                if (view) window.location.hash = view;
                renderShell();
            },
            error: showError,
        });
    }

    function openAdminNotifications() {
        const notifications = data.notifications || [];
        const dialog = new frappe.ui.Dialog({
            title: "Notifications",
            fields: [{ fieldname: "items", fieldtype: "HTML" }],
            primary_action_label: notifications.length ? "Mark all as read" : "Close",
            primary_action: function () {
                if (!notifications.length) return dialog.hide();
                frappe.call({
                    method: "jcnp_management.api.mark_portal_notifications_read",
                    args: { notifications: notifications.map(function (item) { return item.name; }) },
                    callback: function () { data.notifications = []; dialog.hide(); showView(window.location.hash.slice(1) || "home"); },
                });
            },
        });
        const html = notifications.length ? notifications.map(function (item) {
            return `<a class="a-notification" href="${escapeHtml(item.link || "/desk/admin-dashboard#sessions")}"><strong>${escapeHtml(item.subject || "JCNP update")}</strong><span>${escapeHtml(item.email_content || "Open session details")}</span></a>`;
        }).join("") : '<div class="a-empty">You are all caught up.</div>';
        dialog.fields_dict.items.$wrapper.html(html);
        dialog.show();
    }

    function openAssessmentResult(student, type) {
        frappe.call({
            method: "jcnp_management.api.get_assessment_result",
            args: { student: student, assessment_type: type },
            freeze: true,
            freeze_message: "Loading assessment result…",
            callback: function (response) {
                const result = response.message;
                if (!result) return;
                const domains = (result.domains || []).map(function (item, index) {
                    const percentage = Math.max(0, Math.min(100, Number(item.percentage) || 0));
                    return `<div class="a-result-row"><div><strong>${escapeHtml(item.name)}</strong>${index === 0 ? '<span class="a-pill done">Top</span>' : ""}<span>${escapeHtml(percentage.toFixed(0))}%</span></div><div class="a-track"><i style="width:${percentage}%"></i></div></div>`;
                }).join("");
                const responses = (result.responses || []).length ? `<details class="a-result-responses"><summary>View ${result.responses.length} responses</summary>${result.responses.map(function (item) { return `<div><span>${escapeHtml(item.question_no)}. ${escapeHtml(item.question || item.domain)}</span><strong>${escapeHtml(item.score || "—")} / 4</strong></div>`; }).join("")}</details>` : '<div class="a-note">This imported result contains domain scores only.</div>';
                const dialog = new frappe.ui.Dialog({ title: `${type === "mi" ? "MI" : "RIASEC"} result · ${result.student_name}`, size: "large", fields: [{ fieldname: "result", fieldtype: "HTML" }], primary_action_label: "Close", primary_action: function () { dialog.hide(); } });
                dialog.fields_dict.result.$wrapper.html(`<div class="a-result-summary"><strong>${escapeHtml(result.summary || "Completed")}</strong><span>${escapeHtml(result.profile_band || "")} · ${formatDate(result.completed_on)}</span></div><div class="a-results">${domains}</div>${responses}`);
                dialog.show();
            },
        });
    }

    document.addEventListener("click", function (event) {
        if (event.target.closest("[data-correct-riasec]")) { openRiasecCorrection(); return; }
        if (event.target.closest("[data-retry-dashboard]")) {
            document.getElementById("a-content").innerHTML = '<div class="a-loading">Loading programme dashboard…</div>';
            loadDashboard();
            return;
        }
        const viewButton = event.target.closest("[data-view],[data-go]");
        if (viewButton && data) showView(viewButton.dataset.view || viewButton.dataset.go);
        if (event.target.closest("[data-open-calendar]")) window.location.assign("/desk/navigation-session/view/calendar/default");
        if (event.target.closest("[data-open-notifications]") && data) openAdminNotifications();
        const resultButton = event.target.closest("[data-assessment-result]");
        if (resultButton && data) openAssessmentResult(resultButton.dataset.student, resultButton.dataset.assessmentType);

        const navTabButton = event.target.closest("[data-nav-tab]");
        if (navTabButton) { navigatorTab = navTabButton.dataset.navTab; showView("navigators"); }
        const assessmentTabButton = event.target.closest("[data-assessment-tab]");
        if (assessmentTabButton) { assessmentTab = assessmentTabButton.dataset.assessmentTab; showView("assessments"); }

        const approveNavigatorButton = event.target.closest("[data-approve-navigator]");
        if (approveNavigatorButton) {
            approveNavigatorButton.disabled = true;
            frappe.call({
                method: "jcnp_management.api.approve_navigator",
                args: { navigator_profile: approveNavigatorButton.dataset.approveNavigator },
                freeze: true,
                freeze_message: "Approving Navigator and sending login credentials…",
                callback: function (response) {
                    if (response.message && response.message.success) {
                        frappe.show_alert({ message: "Navigator approved and login credentials sent", indicator: "green" });
                        loadDashboard("navigators");
                    }
                },
                error: function () { approveNavigatorButton.disabled = false; },
            });
        }

        const assignButton = event.target.closest("[data-assign]");
        if (assignButton) {
            const student = assignButton.dataset.assign;
            const select = document.querySelector(`[data-nav-for="${CSS.escape(student)}"]`);
            if (!select || !select.value) {
                frappe.msgprint({ title: "Navigator required", message: "Please choose an active Navigator.", indicator: "orange" });
                return;
            }
            assignButton.disabled = true;
            frappe.call({
                method: "jcnp_management.api.assign_navigator",
                args: { student: student, navigator_profile: select.value },
                freeze: true,
                freeze_message: "Assigning Navigator…",
                callback: function (response) {
                    if (response.message && response.message.success) {
                        frappe.show_alert({ message: "Navigator assigned", indicator: "green" });
                        loadDashboard("assignments");
                    }
                },
                error: function () { assignButton.disabled = false; },
            });
        }

        const cancelAssignmentButton = event.target.closest("[data-cancel-assignment]");
        if (cancelAssignmentButton) {
            const assignment = cancelAssignmentButton.dataset.cancelAssignment;
            const studentName = cancelAssignmentButton.dataset.studentName || "this student";
            frappe.confirm(
                `Cancel the Navigator assignment for ${escapeHtml(studentName)}? The student can be assigned to another Navigator afterwards.`,
                function () {
                    cancelAssignmentButton.disabled = true;
                    frappe.call({
                        method: "jcnp_management.api.cancel_navigator_assignment",
                        args: { assignment: assignment },
                        freeze: true,
                        freeze_message: "Cancelling Navigator assignment…",
                        callback: function (response) {
                            if (response.message && response.message.success) {
                                frappe.show_alert({ message: "Navigator assignment cancelled", indicator: "green" });
                                loadDashboard("assignments");
                            }
                        },
                        error: function () { cancelAssignmentButton.disabled = false; },
                    });
                }
            );
        }

        const cancelSessionButton = event.target.closest("[data-cancel-session]");
        if (cancelSessionButton) {
            const session = cancelSessionButton.dataset.cancelSession;
            const studentName = cancelSessionButton.dataset.sessionStudent || "this student";
            frappe.confirm(
                `Cancel the counselling session for ${escapeHtml(studentName)}?`,
                function () {
                    cancelSessionButton.disabled = true;
                    frappe.call({
                        method: "jcnp_management.api.cancel_admin_session",
                        args: { session: session },
                        freeze: true,
                        freeze_message: "Cancelling counselling session…",
                        callback: function (response) {
                            if (response.message && response.message.success) {
                                frappe.show_alert({ message: "Counselling session cancelled", indicator: "green" });
                                loadDashboard("sessions");
                            }
                        },
                        error: function () { cancelSessionButton.disabled = false; },
                    });
                }
            );
        }

        const rescheduleSessionButton = event.target.closest("[data-reschedule-session]");
        if (rescheduleSessionButton) {
            const session = (data.sessions || []).find(function (item) { return item.name === rescheduleSessionButton.dataset.rescheduleSession; });
            if (!session) return;
            frappe.prompt([
                { fieldname: "session_date", fieldtype: "Datetime", label: "New date and time", reqd: 1, default: session.session_date },
                { fieldname: "session_mode", fieldtype: "Select", label: "Mode", reqd: 1, options: "Online\nVideo Call\nPhone\nOffline", default: session.session_mode || "Online" },
            ], function (values) {
                frappe.call({
                    method: "jcnp_management.api.reschedule_admin_session",
                    args: { session: session.name, session_date: values.session_date, session_mode: values.session_mode },
                    freeze: true,
                    freeze_message: "Rescheduling counselling session…",
                    callback: function (response) {
                        if (response.message && response.message.success) {
                            frappe.show_alert({ message: "New session time proposed", indicator: "green" });
                            loadDashboard("sessions");
                        }
                    },
                });
            }, "Reschedule session", "Send new time");
        }

        const editLogButton = event.target.closest("[data-edit-session-log]");
        if (editLogButton) {
            const session = (data.sessions || []).find(function (item) { return item.name === editLogButton.dataset.editSessionLog; });
            if (!session) return;
            frappe.prompt([
                { fieldname: "session_date", fieldtype: "Datetime", label: "Session date and time", reqd: 1, default: session.session_date },
                { fieldname: "session_mode", fieldtype: "Select", label: "Mode", reqd: 1, options: "Online\nVideo Call\nPhone\nOffline", default: session.session_mode || "Online" },
                { fieldname: "discussion_notes", fieldtype: "Text Editor", label: "Discussion notes", reqd: 1, default: session.discussion_notes || "" },
                { fieldname: "action_items", fieldtype: "Small Text", label: "Action items", default: session.action_items || "" },
                { fieldname: "navigator_remarks", fieldtype: "Small Text", label: "Navigator remarks", default: session.navigator_remarks || "" },
            ], function (values) {
                frappe.call({
                    method: "jcnp_management.api.save_admin_session_log",
                    args: Object.assign({ session: session.name }, values),
                    freeze: true,
                    freeze_message: "Updating session log…",
                    callback: function (response) {
                        if (response.message && response.message.success) {
                            frappe.show_alert({ message: "Session log updated", indicator: "green" });
                            loadDashboard("sessions");
                        }
                    },
                });
            }, "Edit session log", "Update log");
        }
    });

    function filterTable(control) {
        const group = control.closest(".a-table-group");
        const query = (group.querySelector("[data-table-search]")?.value || "").trim().toLowerCase();
        const status = (group.querySelector("[data-table-status]")?.value || "").trim().toLowerCase();
        group.querySelectorAll("tbody tr").forEach(function (row) {
            const searchMatch = !query || row.textContent.toLowerCase().includes(query);
            const statusMatch = !status || row.dataset.status === status;
            row.hidden = !(searchMatch && statusMatch);
        });
    }
    document.addEventListener("input", function (event) { if (event.target.matches("[data-table-search]")) filterTable(event.target); });
    document.addEventListener("change", function (event) { if (event.target.matches("[data-table-status]")) filterTable(event.target); });

    document.getElementById("a-logout").addEventListener("click", function () {
        frappe.call({ method: "logout" }).then(function () { window.location.replace("/jcnp-login"); });
    });

    window.addEventListener("hashchange", function () {
        if (data) showView(window.location.hash.slice(1) || "home");
    });

    if (typeof frappe.ready === "function") {
        frappe.ready(function () { loadDashboard(); });
    } else {
        loadDashboard();
    }
})();
