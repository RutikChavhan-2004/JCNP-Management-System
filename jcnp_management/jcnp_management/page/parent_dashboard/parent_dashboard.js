function mountParentDeskPage(wrapper) {
    "use strict";

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "Parent Dashboard",
        single_column: true,
    });

    page.set_title_sub("JCNP Parent Portal");
    frappe.app.sidebar.setup("JCNP Parent Portal");
    page.main.empty();
    page.main.addClass("jcnp-parent-desk-page");

    const stylesheetUrl = "/assets/jcnp_management/css/parent_dashboard.css?v=20260902-2";
    if (!document.querySelector(`link[href="${stylesheetUrl}"]`)) {
        const stylesheet = document.createElement("link");
        stylesheet.rel = "stylesheet";
        stylesheet.href = stylesheetUrl;
        document.head.appendChild(stylesheet);
    }

    $(frappe.render_template("parent_dashboard")).appendTo(page.main);

    frappe.app.sidebar.wrapper
        .off("click.jcnpParentNavigation")
        .on("click.jcnpParentNavigation", 'a[href^="/desk/parent-dashboard#"]', function (event) {
            event.preventDefault();
            if (this.hash === "#logout") {
                frappe.confirm("Are you sure you want to log out?", function () {
                    frappe.call({ method: "logout" }).then(function () {
                        window.location.replace("/jcnp-login");
                    });
                });
                return;
            }
            window.location.assign(this.href);
        });
    frappe.app.sidebar.wrapper.find('a[href^="/desk/parent-dashboard#"]').removeAttr("target");

    initializeParentDashboard();
}

if (frappe.pages) {
    frappe.pages["parent-dashboard"].on_page_load = mountParentDeskPage;
} else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initializeParentDashboard, { once: true });
} else {
    initializeParentDashboard();
}

function initializeParentDashboard() {
    "use strict";

    const validViews = new Set(["home", "children", "consent", "assessments", "reports", "navigator", "sessions", "profile", "help"]);
    const sidebarLabels = {
        home: "Home",
        children: "My Children",
        consent: "Consent & Permissions",
        assessments: "Assessment Status",
        reports: "Career Reports",
        navigator: "My Navigator",
        sessions: "Sessions",
        profile: "My Profile",
        help: "Help & FAQ",
    };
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

    const careerStreams = {
        Realistic: ["Health, sport & physical wellbeing", ["Physiotherapy", "Sports science", "Occupational therapy", "Nursing & allied health"]],
        Investigative: ["Research & applied sciences", ["Environmental studies", "Life sciences", "Data research", "Engineering"]],
        Artistic: ["Design, media & creative expression", ["Visual design", "Media & content", "Writing & publishing", "UX design"]],
        Social: ["People, communication & social impact", ["Psychology & counselling", "Teaching", "Media & journalism", "Social work"]],
        Enterprising: ["Business, leadership & enterprise", ["Management", "Entrepreneurship", "Sales & marketing", "Event management"]],
        Conventional: ["Finance, systems & organisation", ["Accounting & audit", "Banking & compliance", "Business operations", "Process administration"]]
    };

    function scoreOutOfFour(item) {
        const score = Number(item && item.score);
        const value = Number.isFinite(score) ? score : Number(item && item.percentage) / 25;
        return Number.isFinite(value) ? value.toFixed(2).replace(/0$/, "").replace(/\.0$/, "") : "—";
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
        const child = selectedChild();
        if (!child) return pageHead("Career reports", "Career reports", "No child is linked to this account.");
        const report = child.career_profile || {};
        const student = child.student || {};
        const tabs = allChildren().map(function (item) {
            const itemReport = item.career_profile || {};
            return `<button type="button" class="jcnp-child-tab ${item.student.name === student.name ? "active" : ""}" data-action="select-child" data-student="${escapeHtml(item.student.name)}"><span>${escapeHtml(initials(item.student.full_name))}</span>${escapeHtml(item.student.full_name)} <small>Class ${escapeHtml(item.student.class || "—")}${itemReport.ready ? " · report ready" : ""}</small></button>`;
        }).join("");
        if (!report.ready) {
            return `${pageHead("Career reports", `Career report — ${childName(child)}`, "The report will appear after both assessments are completed.")}<div class="jcnp-child-tabs">${tabs}</div><div class="jcnp-empty-children"><h3>Career report not ready</h3><p>${escapeHtml(childName(child))} must complete both assessments before the report can be generated.</p></div>`;
        }

        const intelligences = report.intelligences || [];
        const interests = report.interests || [];
        const topMi = intelligences.slice(0, 3);
        const topRi = interests.slice(0, 3);
        const hollandCode = report.holland_code || topRi.map(function (item) { return item.code; }).join("");
        const summary = report.summary || `${childName(child)}'s strongest intelligences are ${topMi.map(function (item) { return item.name; }).join(", ")}. The leading interests are ${topRi.map(function (item) { return item.name; }).join(", ")}.`;
        const streamCards = interests.slice(0, 4).map(function (interest) {
            const stream = careerStreams[interest.name];
            if (!stream) return "";
            const reason = `${interest.name} is a leading interest (${scoreOutOfFour(interest)}), paired with ${topMi[0] ? `${topMi[0].name} (${scoreOutOfFour(topMi[0])})` : "the student's strongest intelligence"}.`;
            return `<article class="jcnp-report-stream"><h3>${escapeHtml(stream[0])}</h3><p>${escapeHtml(reason)}</p><div class="jcnp-report-tags">${stream[1].map(function (path) { return `<span>${escapeHtml(path)}</span>`; }).join("")}</div></article>`;
        }).join("");
        const generated = formatDate(report.generated_on);
        const title = `Career report — ${childName(child)}`;
        const description = `${generated ? `Generated ${generated} from both assessments. ` : ""}Written for you and your child to read together.`;
        const topMiText = topMi.map(function (item) { return `${item.name} (${scoreOutOfFour(item)})`; }).join(", ");

        return `<header class="jcnp-report-head"><div>${pageHead("Career reports", title, description)}</div><a class="jcnp-action-primary jcnp-report-download" href="${escapeHtml(report.pdf_url || "#")}" download>↓&nbsp; Download PDF</a></header>
            <div class="jcnp-child-tabs">${tabs}</div>
            <article class="jcnp-report-hero"><div class="jcnp-report-code"><strong>${escapeHtml(hollandCode || "—")}</strong><span>Holland code</span></div><div><h2>${escapeHtml(topRi.map(function (item) { return item.name; }).join(" · ") || "Career profile")}</h2><p>Top intelligences: ${escapeHtml(topMiText || "Assessment results pending")}.</p></div></article>
            <article class="jcnp-report-panel"><h2>What this says about ${escapeHtml(String(student.full_name || "the student").split(/\s+/)[0])}</h2><div class="jcnp-report-body"><p>${escapeHtml(summary)}</p><p>Use these results as a starting point for discussion. Interests and strengths can grow with exposure, practice and experience.</p></div></article>
            <article class="jcnp-report-panel"><h2>Streams worth exploring <small>for discussion, not a decision</small></h2><div class="jcnp-report-stream-grid">${streamCards}</div></article>
            <article class="jcnp-report-panel"><h2>How to talk about this at home</h2><div class="jcnp-report-body"><ul class="jcnp-report-list"><li>Ask which part sounds most like them, and which part does not</li><li>Treat the streams as things to try, not things to commit to</li><li>Avoid comparing scores between siblings — the scales are not competitive</li><li>Bring any disagreement to the navigator session; it is useful material</li></ul></div></article>
            <div class="jcnp-report-note">Full item-level answers are in the appendix of the PDF. This report is based on self-reported responses and is not a clinical or psychological evaluation.</div>`;
    }

    function renderNavigator() {
        const child = selectedChild();
        if (!child) return pageHead("My navigator", "My navigator", "No child is linked to this account.");
        const tabs = allChildren().map(function (item) {
            return `<button type="button" class="jcnp-child-tab ${item.student.name === child.student.name ? "active" : ""}" data-action="select-child" data-student="${escapeHtml(item.student.name)}"><span>${escapeHtml(initials(item.student.full_name))}</span>${escapeHtml(item.student.full_name)} <small>Class ${escapeHtml(item.student.class || "—")}</small></button>`;
        }).join("");
        const nav = child.navigator || {};
        const name = [nav.navigator_name, nav.navigator_last_name].filter(Boolean).join(" ");
        if (!name) {
            return `${pageHead("My navigator", "Know your navigator", "Who is guiding your child, how they were verified, and how they work.")}<div class="jcnp-child-tabs">${tabs}</div><div class="jcnp-empty-children"><h3>No navigator for ${escapeHtml(childName(child))} yet</h3><p>A Navigator is assigned by the coordinator when the student is ready for counselling. Their verified profile will appear here.</p></div>`;
        }
        const experience = Number(nav.years_of_experience || 0);
        const specialties = String(nav.specialization || "Student career guidance").split(/[,;\n]+/).map(function (item) { return item.trim(); }).filter(Boolean);
        return `${pageHead("My navigator", "Know your navigator", `Who is guiding ${childName(child)}, how they were verified, and how they work.`)}<div class="jcnp-child-tabs">${tabs}</div>
            <article class="jcnp-navigator-card"><div class="jcnp-navigator-avatar">${escapeHtml(initials(name))}</div><div><div class="jcnp-navigator-title"><strong>${escapeHtml(name)}</strong><span class="jcnp-permission-pill on">Verified volunteer</span></div><p>Career navigator · assigned ${escapeHtml(formatDate(nav.assigned_on) || "by JCNP")}</p><div class="jcnp-navigator-bio">${escapeHtml(name)} is the assigned JCNP Navigator for ${escapeHtml(childName(child))}.${nav.specialization ? ` Their guidance focus includes ${escapeHtml(nav.specialization)}.` : ""}${experience ? ` They bring ${experience} years of experience.` : ""}</div>${nav.email ? `<a class="jcnp-action-primary jcnp-email-link" href="mailto:${escapeHtml(nav.email)}">Send a message</a>` : ""}</div></article>
            <div class="jcnp-profile-grid"><article class="jcnp-profile-card"><h2>Quick facts</h2><dl class="jcnp-profile-facts"><dt>Based in</dt><dd>${escapeHtml(nav.city || "Not specified")}</dd><dt>Speaks</dt><dd>${escapeHtml(nav.languages || "Not specified")}</dd><dt>Experience</dt><dd>${escapeHtml(experience ? `${experience} years` : "Not specified")}</dd><dt>Students guided</dt><dd>${escapeHtml(nav.students_guided || 0)}</dd><dt>Meets</dt><dd>${escapeHtml(nav.availability || (nav.hours_per_month ? `${nav.hours_per_month} hours per month` : "By appointment"))}</dd><dt>Age group</dt><dd>${escapeHtml(nav.preferred_student_age_group || "JCNP students")}</dd></dl></article>
            <article class="jcnp-profile-card"><h2>Background</h2><dl class="jcnp-profile-facts"><dt>Qualification</dt><dd>${escapeHtml(nav.qualification || "JCNP Navigator")}</dd><dt>Specialisation</dt><dd>${escapeHtml(nav.specialization || "Student career guidance")}</dd><dt>Verified</dt><dd>${escapeHtml(formatDate(nav.verified_on) || "By the JCNP coordinator")}</dd><dt>Assignment</dt><dd>${escapeHtml(nav.assignment_status || "Assigned")}</dd></dl></article></div>
            <article class="jcnp-profile-card jcnp-full-card"><h2>What ${escapeHtml(name)} usually helps with</h2><div class="jcnp-navigator-tags">${specialties.concat(["Understanding assessment results", "Subject and stream choices", "Career exploration", "Planning practical next steps"]).map(function (item) { return `<span>${escapeHtml(item)}</span>`; }).join("")}</div></article>
            <div class="jcnp-programme-note"><p><strong>Good to know.</strong> JCNP Navigators are verified volunteers. A parent or guardian may join a session, and career decisions remain with the student and family.</p></div>`;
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

    function renderProfile() {
        const parent = dashboardData.parent || {};
        const enrolled = allChildren().map(childName).join(", ") || "No children linked";
        return `${pageHead("My profile", "My profile", "Your contact details and how the programme reaches you.")}
            <div class="jcnp-profile-grid"><article class="jcnp-profile-card"><h2>Parent details</h2><dl class="jcnp-profile-facts"><dt>Parent ID</dt><dd>${escapeHtml(parent.name || "—")}</dd><dt>Name</dt><dd>${escapeHtml(parent.full_name || "Parent")}</dd><dt>Relationship</dt><dd>${escapeHtml(parent.relationship || "Not specified")}</dd><dt>Email</dt><dd>${escapeHtml(parent.email || "Not specified")}</dd><dt>Phone</dt><dd>${escapeHtml(parent.mobile_no || "Not specified")}</dd><dt>City</dt><dd>${escapeHtml(parent.city || "Not specified")}</dd><dt>Language</dt><dd>${escapeHtml(parent.preferred_language || "Not specified")}</dd></dl></article>
            <article class="jcnp-profile-card"><h2>Programme access</h2><dl class="jcnp-profile-facts"><dt>Account type</dt><dd>Parent</dd><dt>Children enrolled</dt><dd>${escapeHtml(String(allChildren().length))}</dd><dt>Student profiles</dt><dd>${escapeHtml(enrolled)}</dd><dt>Reports ready</dt><dd>${escapeHtml(String((dashboardData.counts || {}).reports_ready || 0))}</dd><dt>Pending assessments</dt><dd>${escapeHtml(String((dashboardData.counts || {}).children_with_pending_assessments || 0))}</dd></dl><div class="jcnp-consent-note">Contact the JCNP programme coordinator if any locked registration detail needs to be corrected.</div></article></div>`;
    }

    function renderHelp() {
        return `${pageHead("Help & FAQ", "Help & FAQ", "Help with the JCNP Parent Portal.")}<section class="jcnp-permission-card"><h2>Need help?</h2><div class="jcnp-permission-row"><div><strong>Assessment or consent support</strong><p>Contact your JCNP coordinator for secure links, consent changes, or account access.</p></div></div></section>${programmeNote()}`;
    }

    function renderCurrentView() {
        const target = document.getElementById("parent-dashboard-view");
        if (!target) return;
        const renderers = { home: renderHome, children: renderChildren, consent: renderConsent, assessments: renderAssessments, reports: renderReports, navigator: renderNavigator, sessions: renderSessions, profile: renderProfile, help: renderHelp };
        target.innerHTML = (renderers[currentView] || renderHome)();
        document.querySelectorAll(".jcnp-parent-nav[data-view]").forEach(function (link) {
            const isActive = link.dataset.view === currentView;
            link.classList.toggle("active", isActive);
            if (isActive) link.setAttribute("aria-current", "page");
            else link.removeAttribute("aria-current");
        });
        updateParentSidebarActive();
        window.scrollTo({ top: 0, behavior: "auto" });
    }

    function updateParentSidebarActive() {
        const applyActiveState = function () {
            document.querySelectorAll(".body-sidebar .standard-sidebar-item.active-sidebar")
                .forEach(function (item) { item.classList.remove("active-sidebar"); });

            const activeLabel = sidebarLabels[currentView] || sidebarLabels.home;
            const activeItem = Array.from(document.querySelectorAll(".body-sidebar .sidebar-item-container"))
                .find(function (item) { return item.getAttribute("item-name") === activeLabel; });
            activeItem?.querySelector(":scope > .standard-sidebar-item")?.classList.add("active-sidebar");
        };

        applyActiveState();
        requestAnimationFrame(applyActiveState);
        setTimeout(applyActiveState, 150);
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
            selectedStudent = child.student.name;
            const selector = document.getElementById("parent-child-selector");
            if (selector) selector.value = selectedStudent;
            updateSelectedChildSummary();
            setView("reports", true);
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
        if (loading) loading.innerHTML = '<div class="jcnp-parent-error"><h3>Unable to load dashboard</h3><p>Please try again.</p><button type="button" class="jcnp-action-secondary" data-parent-retry>Try again</button></div>';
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
            if (event.target.closest("[data-parent-retry]")) {
                const loading = document.getElementById("parent-dashboard-loading");
                if (loading) loading.textContent = "Loading dashboard...";
                loadDashboard();
                return;
            }
            const nav = event.target.closest(".jcnp-parent-nav[data-view]");
            if (nav) { event.preventDefault(); setView(nav.dataset.view, true); return; }
            const button = event.target.closest("[data-action][data-student]");
            if (button) handleAction(button);
        });
        window.addEventListener("hashchange", function () { setView(window.location.hash.slice(1), false); });
    }

    bindEvents();
    loadDashboard();
}
