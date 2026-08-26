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
        return `<div class="a-crumb">${escapeHtml(crumb)}</div><h1 class="a-title">${escapeHtml(title)}</h1><p class="a-subtitle">${escapeHtml(subtitle)}</p>`;
    }

    function pill(value, display) {
        return `<span class="a-pill ${escapeHtml(slug(value))}">${escapeHtml(display || value || "—")}</span>`;
    }

    function assessmentPill(status) {
        return pill(status === "Completed" ? "done" : status, status || "Not Started");
    }

    function table(headers, rows, emptyText) {
        if (!rows.length) return `<div class="a-card"><div class="a-empty">${escapeHtml(emptyText || "No records found.")}</div></div>`;
        return `<div class="a-card a-table-wrap"><table class="a-table"><thead><tr>${headers.map(function (header) { return `<th>${escapeHtml(header)}</th>`; }).join("")}</tr></thead><tbody>${rows.map(function (row) { return `<tr>${row.map(function (cell) { return `<td>${cell}</td>`; }).join("")}</tr>`; }).join("")}</tbody></table></div>`;
    }

    function renderHome() {
        const c = data.counts || {};
        const recent = (data.sessions || []).slice(0, 8).map(function (session) {
            return [escapeHtml(session.navigator_name || "—"), escapeHtml(session.student_name || "—"), formatDate(session.session_date), pill(session.status)];
        });
        return head("Programme", "Programme dashboard", "A live snapshot of JCNP — enrolment, testing progress, and what needs action today.")
            + `<div class="a-grid3"><div class="a-number"><label>Students enrolled</label><strong>${c.students || 0}</strong><small>programme total</small></div><div class="a-number"><label>Both tests done</label><strong>${c.both_tests_done || 0}</strong><small>of ${c.students || 0} enrolled</small></div><div class="a-number"><label>Sessions held</label><strong>${c.sessions || 0}</strong><small>across all navigators</small></div></div>`
            + `<section class="a-section"><div class="a-section-title">Needs attention</div><div class="a-shortcuts"><button class="a-shortcut" data-go="assignments"><span class="a-shortcut-icon">⚑</span><span><strong>${c.awaiting_assignment || 0}</strong><small>Awaiting assignment</small></span></button><button class="a-shortcut" data-go="students"><span class="a-shortcut-icon">▤</span><span><strong>${c.tests_pending || 0}</strong><small>Tests pending</small></span></button><button class="a-shortcut" data-go="navigators"><span class="a-shortcut-icon">✓</span><span><strong>${c.navigator_applications || 0}</strong><small>Navigator applications</small></span></button></div></section>`
            + `<section class="a-section"><div class="a-section-title">Recent activity</div>${table(["Navigator", "Student", "Date", "Status"], recent, "No counselling sessions have been logged yet.")}</section>`;
    }

    function renderStudents() {
        const rows = (data.students || []).map(function (row) {
            const student = row.student || {};
            const navigator = row.navigator || {};
            return [
                `<strong>${escapeHtml(student.full_name || student.name)}</strong>`,
                escapeHtml(student.class ? `Class ${student.class}` : "—"),
                assessmentPill((row.mi || {}).assessment_status),
                assessmentPill((row.riasec || {}).assessment_status),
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
                `<strong>${escapeHtml(fullName(parent, "first_name", "last_name", parent.name))}</strong>`,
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
                `<strong>${escapeHtml(name)}</strong>`,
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
            return [
                `<strong>${escapeHtml(row.student.full_name || row.student.name)}</strong>`,
                escapeHtml(row.student.class ? `Class ${row.student.class}` : "—"),
                assessmentPill(assessment.assessment_status),
                formatDate(assessment.completed_on),
            ];
        });
        return head("Assessments", "Assessments", "MI and RIASEC completion across all students.")
            + `<div class="a-tabs"><button class="a-tab ${assessmentTab === "mi" ? "active" : ""}" data-assessment-tab="mi">MI Results</button><button class="a-tab ${assessmentTab === "riasec" ? "active" : ""}" data-assessment-tab="riasec">RIASEC Results</button></div>`
            + table(["Student", "Class", "Status", "Completed"], rows, "No assessment records found.");
    }

    function renderReports() {
        const rows = (data.students || []).filter(function (row) { return row.report; }).map(function (row) {
            const report = row.report || {};
            const navigator = row.navigator || {};
            return [
                `<strong>${escapeHtml(row.student.full_name || row.student.name)}</strong>`,
                `<strong>${escapeHtml(report.holland_code || (row.riasec || {}).holland_code || "—")}</strong>`,
                escapeHtml(fullName(navigator, "navigator_name", "navigator_last_name", "Unassigned")),
                report.report_pdf ? `<a class="a-btn" href="${escapeHtml(report.report_pdf)}" target="_blank" rel="noopener">↓ PDF</a>` : pill(report.report_status || "Pending"),
            ];
        });
        return head("Career Reports", "Career reports", "Reports are generated automatically after both assessments are completed.") + `<section class="a-section">${table(["Student", "Holland code", "Navigator", "Action"], rows, "No career reports have been generated yet.")}</section>`;
    }

    function activeNavigatorOptions() {
        return (data.navigators || []).filter(function (nav) { return nav.status === "Active" || Number(nav.active); }).map(function (nav) {
            return `<option value="${escapeHtml(nav.name)}">${escapeHtml(fullName(nav, "navigator_name", "navigator_last_name", nav.name))}</option>`;
        }).join("");
    }

    function renderAssignments() {
        const waiting = (data.students || []).filter(function (row) {
            return (row.mi || {}).assessment_status === "Completed" && (row.riasec || {}).assessment_status === "Completed" && !row.assignment;
        });
        const rows = waiting.map(function (row) {
            return [
                `<strong>${escapeHtml(row.student.full_name || row.student.name)}</strong>`,
                escapeHtml(row.student.class ? `Class ${row.student.class}` : "—"),
                `<strong>${escapeHtml((row.riasec || {}).holland_code || "—")}</strong>`,
                `<select class="a-select" data-nav-for="${escapeHtml(row.student.name)}"><option value="">Choose navigator…</option>${activeNavigatorOptions()}</select> <button class="a-btn primary" data-assign="${escapeHtml(row.student.name)}">Assign</button>`,
            ];
        });
        return head("Assignments", "Navigator assignments", "Students who completed both assessments and are waiting for a navigator.") + `<section class="a-section">${table(["Student", "Class", "Holland code", "Assign to"], rows, "Every assessment-ready student has a navigator assigned.")}</section>`;
    }

    function renderSessions() {
        const rows = (data.sessions || []).map(function (session) {
            return [escapeHtml(session.navigator_name || "—"), escapeHtml(session.student_name || "—"), formatDate(session.session_date), escapeHtml(session.session_mode || "—"), pill(session.status)];
        });
        return head("Counselling Sessions", "Counselling sessions", "Every session logged by a navigator.") + `<section class="a-section">${table(["Navigator", "Student", "Date", "Mode", "Status"], rows, "No counselling sessions found.")}</section>`;
    }

    function renderConsent() {
        const rows = (data.consents || []).map(function (consent) {
            return [escapeHtml(consent.student_name || "—"), escapeHtml(consent.parent_name || "—"), pill(consent.consent_status), formatDate(consent.consent_date || consent.consented_on), escapeHtml(consent.consent_version || "—")];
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
        return head("Settings", "Programme settings", "Configuration for the whole programme.") + `<section class="a-section"><div class="a-card"><div class="a-card-head">Programme details<a class="a-btn" style="margin-left:auto" href="/app/jcnp-settings">Edit in Desk</a></div><div class="a-card-body"><dl class="a-kv"><dt>Programme name</dt><dd>${escapeHtml(s.programme_name || "Jain Career Navigation Programme")}</dd><dt>Programme email</dt><dd>${escapeHtml(s.programme_email || "—")}</dd><dt>Admin email</dt><dd>${escapeHtml(s.admin_email || "—")}</dd><dt>Site URL</dt><dd>${escapeHtml(s.site_url || "—")}</dd><dt>Consent version</dt><dd>${escapeHtml(s.consent_version || "—")}</dd><dt>WhatsApp</dt><dd>${pill(Number(s.whatsapp_enabled) ? "Active" : "Inactive")}</dd><dt>Parent OTP</dt><dd>${pill(Number(s.parent_mobile_otp_enabled) ? "Active" : "Inactive")}</dd><dt>Student login</dt><dd>${pill(Number(s.student_login_enabled) ? "Active" : "Inactive")}</dd></dl></div></div></section>`;
    }

    const views = { home: renderHome, students: renderStudents, parents: renderParents, navigators: renderNavigators, assessments: renderAssessments, reports: renderReports, assignments: renderAssignments, sessions: renderSessions, consent: renderConsent, analytics: renderAnalytics, settings: renderSettings };

    function showView(view) {
        const selected = views[view] ? view : "home";
        document.querySelectorAll("[data-view]").forEach(function (button) { button.classList.toggle("active", button.dataset.view === selected); });
        document.getElementById("a-content").innerHTML = views[selected]();
        if (window.location.hash !== `#${selected}`) history.replaceState(null, "", `#${selected}`);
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
        document.getElementById("a-content").innerHTML = '<div class="a-error"><strong>Unable to load admin dashboard.</strong><p>Please refresh the page or check your JCNP Admin role.</p></div>';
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

    document.addEventListener("click", function (event) {
        const viewButton = event.target.closest("[data-view],[data-go]");
        if (viewButton && data) showView(viewButton.dataset.view || viewButton.dataset.go);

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
    });

    document.getElementById("a-logout").addEventListener("click", function () {
        frappe.call({ method: "logout" }).then(function () { window.location.replace("/jcnp-login"); });
    });

    frappe.ready(function () { loadDashboard(); });
})();
