(function () {
    "use strict";

    const validViews = new Set(["home", "children", "consent", "assessments", "reports", "navigator", "sessions", "help"]);
    let dashboardData = { children: [], attention_items: [] };
    let selectedStudent = null;
    let currentView = "home";

    function escapeHtml(value) {
        return String(value == null ? "" : value)
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;").replace(/'/g, "&#039;");
    }

    function setText(id, value) {
        const element = document.getElementById(id);
        if (element) element.textContent = value == null || value === "" ? "—" : value;
    }

    function initials(name) {
        return String(name || "Parent").trim().split(/\s+/).slice(0, 2)
            .map(function (part) { return part.charAt(0).toUpperCase(); }).join("");
    }

    function formatDate(value) {
        if (!value) return "";
        const date = new Date(String(value).replace(" ", "T"));
        return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleDateString(
            undefined, { day: "numeric", month: "short", year: "numeric" }
        );
    }

    function allChildren() {
        return Array.isArray(dashboardData.children) ? dashboardData.children : [];
    }

    function childName(child) {
        return child && child.student && child.student.full_name || "Student";
    }

    function findChild(studentName) {
        return allChildren().find(function (child) { return child.student.name === studentName; });
    }

    function selectedChild() {
        return findChild(selectedStudent) || allChildren()[0] || null;
    }

    function isComplete(status) {
        return status === "Completed";
    }

    function pageHead(eyebrow, title, description) {
        return `<header class="jcnp-view-head"><div class="jcnp-eyebrow">${escapeHtml(eyebrow)}</div>
            <h1>${escapeHtml(title)}</h1>${description ? `<p>${escapeHtml(description)}</p>` : ""}</header>`;
    }

    function statusBadge(label, status, complete, report) {
        let text;
        if (report) text = "Report ready";
        else if (complete) text = `${label} done`;
        else text = `${label} ${status === "In Progress" ? "in progress" : "pending"}`;
        return `<span class="jcnp-status-badge ${complete ? "done" : "pending"}${report ? " report" : ""}">${escapeHtml(text)}</span>`;
    }

    function renderSelector() {
        const selector = document.getElementById("parent-child-selector");
        if (!selector) return;
        selector.replaceChildren();
        if (!allChildren().length) {
            const option = document.createElement("option");
            option.textContent = "No children linked";
            option.value = "";
            selector.appendChild(option);
            selectedStudent = null;
            setText("selected-child-summary", "No student profile is linked to this account.");
            return;
        }
        allChildren().forEach(function (child) {
            const option = document.createElement("option");
            option.value = child.student.name;
            option.textContent = childName(child);
            selector.appendChild(option);
        });
        if (!selectedStudent || !findChild(selectedStudent)) selectedStudent = allChildren()[0].student.name;
        selector.value = selectedStudent;
        updateSelectedChildSummary();
    }

    function updateSelectedChildSummary() {
        const child = selectedChild();
        if (!child) return;
        setText("selected-child-summary", `Class ${child.student.class || "—"} · ${child.career_profile.ready ? "report ready" : "report pending"}`);
    }

    function homeChildCard(child) {
        const student = child.student || {};
        const mi = child.assessment_status && child.assessment_status.mi || {};
        const riasec = child.assessment_status && child.assessment_status.riasec || {};
        const profile = child.career_profile || {};
        let action = '<button type="button" class="jcnp-action-secondary" disabled>Report not ready</button>';
        if (profile.ready) action = `<button type="button" class="jcnp-action-primary" data-action="report" data-student="${escapeHtml(student.name)}">Read career report</button>`;
        else if (!isComplete(mi.status) || !isComplete(riasec.status)) action = `<button type="button" class="jcnp-action-secondary" data-action="reminder" data-student="${escapeHtml(student.name)}">Send a reminder</button>`;
        return `<article class="jcnp-child-card"><div class="jcnp-child-top"><div class="jcnp-child-avatar">${escapeHtml(initials(student.full_name))}</div>
            <div class="jcnp-child-info"><h3>${escapeHtml(student.full_name || "Student")}</h3><p>Class ${escapeHtml(student.class || "—")} · ${escapeHtml(student.school || "School not provided")}</p></div></div>
            <div class="jcnp-child-status">${statusBadge("MI", mi.status, isComplete(mi.status))}${statusBadge("RIASEC", riasec.status, isComplete(riasec.status))}${profile.ready ? statusBadge("Report", "ready", true, true) : ""}</div>
            <div class="jcnp-child-action">${action}</div></article>`;
    }

    function attentionMeta(item) {
        const parts = [];
        if (item.started_on) parts.push(`Started ${formatDate(item.started_on)}`);
        if (item.date) parts.push(formatDate(item.date));
        if (Number(item.question_count) > 0) parts.push(`${item.question_count} questions`);
        if (!parts.length) parts.push(`Status: ${item.status || "Pending"}`);
        return parts.join(" · ");
    }

    function attentionList() {
        const items = Array.isArray(dashboardData.attention_items) ? dashboardData.attention_items : [];
        if (!items.length) return '<div class="jcnp-attention-list"><div class="jcnp-attention-empty"><span>✓</span><div><strong>Everything looks good</strong><p>There are no pending actions for your children.</p></div></div></div>';
        return `<div class="jcnp-attention-list">${items.map(function (item) {
            return `<article class="jcnp-attention-item"><div class="jcnp-attention-icon">!</div><div class="jcnp-attention-content"><strong>${escapeHtml(item.title)}</strong><p>${escapeHtml(attentionMeta(item))}</p></div>
                <button type="button" class="jcnp-attention-button" data-action="${escapeHtml(item.action)}" data-student="${escapeHtml(item.student)}">${item.action === "reminder" ? "Resend link" : "Review"}</button></article>`;
        }).join("")}</div>`;
    }

    function programmeNote() {
        return '<section class="jcnp-programme-note"><p>JCNP is free, volunteer-led and never recommends a paid course, college or coaching centre. If anyone contacts you claiming otherwise, tell the coordinator.</p></section>';
    }

    function renderHome() {
        const parent = dashboardData.parent || {};
        const name = parent.first_name || parent.full_name || "Parent";
        const cards = allChildren().length ? allChildren().map(homeChildCard).join("") : '<div class="jcnp-empty-children"><h3>No children linked</h3><p>No student profile is linked to this parent account.</p></div>';
        return `${pageHead("Home", `Welcome, ${name}`, dashboardData.summary)}
            <section class="jcnp-parent-section"><div class="jcnp-children-grid">${cards}</div></section>
            <section class="jcnp-parent-section"><div class="jcnp-section-heading"><h2>Needs your attention</h2></div>${attentionList()}</section>${programmeNote()}`;
    }

    function renderChildren() {
        const cards = allChildren().map(function (child) {
            const student = child.student || {};
            const navigator = child.navigator || {};
            const navigatorName = [navigator.navigator_name, navigator.navigator_last_name].filter(Boolean).join(" ");
            return `<article class="jcnp-child-detail-card"><div class="jcnp-child-detail-top"><div class="jcnp-child-top"><div class="jcnp-child-avatar">${escapeHtml(initials(student.full_name))}</div><div class="jcnp-child-info"><h3>${escapeHtml(student.full_name)}</h3><p>Class ${escapeHtml(student.class || "—")} · ${escapeHtml(student.school || "School not provided")}${student.city ? ` · ${escapeHtml(student.city)}` : ""}</p></div></div>
                <button class="jcnp-open-button" type="button" data-action="open-child" data-student="${escapeHtml(student.name)}">Open <span>›</span></button></div>
                <dl class="jcnp-child-details"><dt>Student ID</dt><dd>${escapeHtml(student.name)}</dd><dt>Enrolled</dt><dd>${escapeHtml(formatDate(student.creation) || "—")}</dd><dt>Navigator</dt><dd>${escapeHtml(navigatorName || "Assigned after both assessments")}</dd></dl></article>`;
        }).join("");
        return `${pageHead("My children", "My children", "Everyone you have enrolled in the programme.")}
            <div class="jcnp-child-detail-list">${cards || '<div class="jcnp-empty-children"><h3>No children linked</h3><p>No student profile is linked to this parent account.</p></div>'}</div>
            <a class="jcnp-enrol-button" href="/jcnp-interest-form">Enrol another child</a>`;
    }

    function consentPill(value, required) {
        const approved = Boolean(Number(value));
        const label = required ? (approved ? "Given" : "Pending") : (approved ? "Allowed" : "Not allowed");
        return `<span class="jcnp-permission-pill ${approved ? "on" : "off"}">${label}</span>`;
    }

    function renderConsent() {
        const child = selectedChild();
        if (!child) return pageHead("Consent & permissions", "Consent & permissions", "No child is linked to this account.");
        const consent = child.consent_status || {};
        const tabs = allChildren().map(function (item) {
            return `<button type="button" class="jcnp-child-tab ${item.student.name === child.student.name ? "active" : ""}" data-action="select-child" data-student="${escapeHtml(item.student.name)}"><span>${escapeHtml(initials(item.student.full_name))}</span>${escapeHtml(item.student.full_name)} <small>Class ${escapeHtml(item.student.class || "—")}</small></button>`;
        }).join("");
        const rows = [
            ["Take part in the assessments", "Required for the JCNP assessment journey.", consent.assessment_participation, true],
            ["Generate the career profile report", "Required to create the student's career profile.", consent.report_generation, true],
            ["Share results with the assigned navigator", "The assigned navigator can use results for counselling.", consent.share_report_with_navigator, false],
            ["Allow contact by the navigator", "The assigned navigator may contact the family for sessions.", consent.contact_by_navigator, false],
            ["Use anonymised data for programme research", "Scores may be used without student or school identity.", consent.anonymised_programme_statistics, false]
        ];
        return `${pageHead("Consent & permissions", "Consent & permissions", "What you have agreed to for each child. Assessment results remain available to you.")}
            <div class="jcnp-child-tabs">${tabs}</div><section class="jcnp-permission-card"><h2>For ${escapeHtml(childName(child))}</h2>
            ${rows.map(function (row) { return `<div class="jcnp-permission-row"><div><strong>${escapeHtml(row[0])}</strong><p>${escapeHtml(row[1])}</p></div>${consentPill(row[2], row[3])}</div>`; }).join("")}</section>
            <div class="jcnp-consent-note">Consent status: <strong>${escapeHtml(consent.consent_status || "Pending")}</strong>${consent.consented_on || consent.consent_date ? ` · recorded ${escapeHtml(formatDate(consent.consented_on || consent.consent_date))}` : ""}. Contact the JCNP coordinator if consent must be changed.</div>`;
    }

    function assessmentStatus(status) {
        const complete = isComplete(status);
        const progress = status === "In Progress";
        return `<span class="jcnp-table-status ${complete ? "complete" : progress ? "progress" : "waiting"}">${escapeHtml(status || "Not Started")}</span>`;
    }

    function renderAssessments() {
        const rows = allChildren().map(function (child) {
            const student = child.student || {};
            const mi = child.assessment_status.mi || {};
            const riasec = child.assessment_status.riasec || {};
            const report = child.career_profile || {};
            const action = report.ready ? `<button type="button" class="jcnp-open-button" data-action="report" data-student="${escapeHtml(student.name)}">Read</button>` : (!isComplete(mi.status) || !isComplete(riasec.status) ? `<button type="button" class="jcnp-open-button" data-action="reminder" data-student="${escapeHtml(student.name)}">Resend link</button>` : "");
            return `<tr><td><strong>${escapeHtml(student.full_name)}</strong><span>Class ${escapeHtml(student.class || "—")}</span></td>
                <td>${assessmentStatus(mi.status)}<span>${escapeHtml(formatDate(mi.completed_on || mi.started_on) || `${mi.question_count || 0} questions`)}</span></td>
                <td>${assessmentStatus(riasec.status)}<span>${escapeHtml(formatDate(riasec.completed_on || riasec.started_on) || `${riasec.question_count || 0} questions`)}</span></td>
                <td><span class="jcnp-table-status ${report.ready ? "report" : "waiting"}">${report.ready ? "Ready" : "Waiting"}</span></td><td>${action}</td></tr>`;
        }).join("");
        return `${pageHead("Assessment status", "Assessment status", "Where each child has reached, and what is still outstanding.")}
            <div class="jcnp-table-wrap"><table class="jcnp-assessment-table"><thead><tr><th>Child</th><th>MI Assessment</th><th>RIASEC Assessment</th><th>Career report</th><th></th></tr></thead><tbody>${rows || '<tr><td colspan="5">No children linked.</td></tr>'}</tbody></table></div>
            <div class="jcnp-information-note">A career report can be generated after both assessments are completed. A navigator is assigned after that.</div>`;
    }

    function renderReports() {
        const cards = allChildren().map(function (child) {
            const report = child.career_profile || {};
            return `<article class="jcnp-list-card"><div><strong>${escapeHtml(childName(child))}</strong><p>${report.ready ? `Career report${report.version ? ` · ${escapeHtml(report.version)}` : ""}${report.generated_on ? ` · ${escapeHtml(formatDate(report.generated_on))}` : ""}` : "Career report is not generated yet."}</p></div>${report.ready ? `<button type="button" class="jcnp-action-primary" data-action="report" data-student="${escapeHtml(child.student.name)}">Read report</button>` : '<span class="jcnp-table-status waiting">Waiting</span>'}</article>`;
        }).join("");
        return `${pageHead("Career reports", "Career reports", "Career profiles generated from completed assessments.")}<div class="jcnp-list-stack">${cards || "No children linked."}</div>`;
    }

    function renderNavigator() {
        const cards = allChildren().map(function (child) {
            const nav = child.navigator || {};
            const name = [nav.navigator_name, nav.navigator_last_name].filter(Boolean).join(" ");
            return `<article class="jcnp-list-card"><div><strong>${escapeHtml(childName(child))}</strong><p>${name ? `Navigator: ${escapeHtml(name)}${nav.specialization ? ` · ${escapeHtml(nav.specialization)}` : ""}` : "Navigator has not been assigned yet."}</p></div>${name ? '<span class="jcnp-table-status complete">Assigned</span>' : '<span class="jcnp-table-status waiting">Not assigned</span>'}</article>`;
        }).join("");
        return `${pageHead("My navigator", "My navigator", "Navigator assignment for each child.")}<div class="jcnp-list-stack">${cards || "No children linked."}</div>`;
    }

    function renderSessions() {
        const rows = [];
        allChildren().forEach(function (child) {
            (child.sessions || []).forEach(function (session) {
                rows.push(`<article class="jcnp-list-card"><div><strong>${escapeHtml(childName(child))}</strong><p>${escapeHtml(formatDate(session.session_date) || "Date not set")} · ${escapeHtml(session.session_mode || "Mode not set")}</p></div><span class="jcnp-table-status ${session.status === "Completed" ? "complete" : "progress"}">${escapeHtml(session.status || "Scheduled")}</span></article>`);
            });
        });
        return `${pageHead("Sessions", "Sessions", "Counselling sessions scheduled for your children.")}<div class="jcnp-list-stack">${rows.join("") || '<div class="jcnp-empty-children"><h3>No sessions scheduled</h3><p>Your navigator will contact you when a session is ready to book.</p></div>'}</div>`;
    }

    function renderHelp() {
        return `${pageHead("Help & FAQ", "Help & FAQ", "Help with the JCNP Parent Portal.")}<section class="jcnp-permission-card"><h2>Need help?</h2><div class="jcnp-permission-row"><div><strong>Assessment or consent support</strong><p>Contact your JCNP coordinator for secure links, consent changes, or account access.</p></div></div></section>${programmeNote()}`;
    }

    function renderCurrentView() {
        const target = document.getElementById("parent-dashboard-view");
        if (!target) return;
        const renderers = { home: renderHome, children: renderChildren, consent: renderConsent, assessments: renderAssessments, reports: renderReports, navigator: renderNavigator, sessions: renderSessions, help: renderHelp };
        target.innerHTML = (renderers[currentView] || renderHome)();
        document.querySelectorAll(".jcnp-parent-nav[data-view]").forEach(function (link) { link.classList.toggle("active", link.dataset.view === currentView); });
        window.scrollTo({ top: 0, behavior: "auto" });
    }

    function setView(view, updateHash) {
        currentView = validViews.has(view) ? view : "home";
        if (updateHash && window.location.hash !== `#${currentView}`) window.location.hash = currentView;
        renderCurrentView();
    }

    function handleAction(button) {
        const child = findChild(button.dataset.student);
        if (!child) return;
        if (button.dataset.action === "select-child") {
            selectedStudent = child.student.name;
            const selector = document.getElementById("parent-child-selector");
            if (selector) selector.value = selectedStudent;
            updateSelectedChildSummary();
            renderCurrentView();
            return;
        }
        if (button.dataset.action === "open-child") {
            selectedStudent = child.student.name;
            updateSelectedChildSummary();
            setView("assessments", true);
            return;
        }
        if (button.dataset.action === "report") {
            const url = child.career_profile && child.career_profile.pdf_url;
            if (url) window.open(url, "_blank", "noopener");
            else frappe.msgprint({ title: "Career Report", message: "The report is generated, but no PDF is attached yet.", indicator: "orange" });
            return;
        }
        if (button.dataset.action === "reminder") {
            frappe.msgprint({ title: "Assessment reminder", message: `Please contact the JCNP coordinator to resend ${escapeHtml(childName(child))}'s secure assessment link.`, indicator: "blue" });
            return;
        }
        if (button.dataset.action === "review") {
            selectedStudent = child.student.name;
            updateSelectedChildSummary();
            setView("consent", true);
        }
    }

    function renderDashboard(data) {
        dashboardData = data || { children: [], attention_items: [] };
        const parent = dashboardData.parent || {};
        const parentName = parent.full_name || dashboardData.parent_name || "Parent";
        selectedStudent = allChildren()[0] && allChildren()[0].student.name || null;
        setText("parent-header-name", parentName);
        setText("parent-avatar", initials(parentName));
        setText("parent-role", `Parent · ${allChildren().length} ${allChildren().length === 1 ? "child" : "children"}`);
        setText("children-count-card", allChildren().length);
        renderSelector();
        const attentionTypes = new Set((dashboardData.attention_items || []).map(function (item) { return item.type; }));
        document.querySelectorAll("[data-alert-type]").forEach(function (dot) { dot.hidden = !attentionTypes.has(dot.dataset.alertType); });
        currentView = validViews.has(window.location.hash.slice(1)) ? window.location.hash.slice(1) : "home";
        renderCurrentView();
        const loading = document.getElementById("parent-dashboard-loading");
        const content = document.getElementById("parent-dashboard-content");
        if (loading) loading.style.display = "none";
        if (content) content.style.display = "block";
        console.log("Parent dashboard loaded:", parentName, `${allChildren().length} children`);
    }

    function showError(error) {
        console.error("Parent Dashboard Error:", error);
        const loading = document.getElementById("parent-dashboard-loading");
        if (loading) loading.innerHTML = '<div class="jcnp-parent-error"><h3>Unable to load dashboard</h3><p>Please refresh and try again.</p></div>';
    }

    function loadDashboard() {
        frappe.call({ method: "jcnp_management.api.get_parent_dashboard", callback: function (response) {
            if (!response.message || response.message.success === false) return showError("No dashboard data returned");
            renderDashboard(response.message);
        }, error: showError });
    }

    function bindEvents() {
        document.getElementById("parent-child-selector")?.addEventListener("change", function () {
            selectedStudent = this.value;
            updateSelectedChildSummary();
            renderCurrentView();
        });
        document.getElementById("parent-logout")?.addEventListener("click", function () {
            frappe.call({ method: "logout", callback: function () { window.location.href = "/jcnp-login"; } });
        });
        document.addEventListener("click", function (event) {
            const nav = event.target.closest(".jcnp-parent-nav[data-view]");
            if (nav) { event.preventDefault(); setView(nav.dataset.view, true); return; }
            const button = event.target.closest("[data-action][data-student]");
            if (button) handleAction(button);
        });
        window.addEventListener("hashchange", function () { setView(window.location.hash.slice(1), false); });
    }

    function init() { bindEvents(); loadDashboard(); }
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
    else init();
})();
