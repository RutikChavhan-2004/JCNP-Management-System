(function () {
    "use strict";

    let dashboard = null;
    let currentView = "home";
    let availabilitySaving = false;

    function escapeHtml(value) {
        const node = document.createElement("div");
        node.textContent = value == null ? "" : String(value);
        return node.innerHTML;
    }

    function plainText(value) {
        const node = document.createElement("div");
        node.innerHTML = value == null ? "" : String(value);
        return (node.textContent || "").trim();
    }

    function formatDate(value) {
        if (!value) return "—";
        const date = new Date(String(value).replace(" ", "T"));
        return Number.isNaN(date.getTime()) ? escapeHtml(value) : date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
    }

    function formatDateTime(value) {
        if (!value) return "—";
        const date = new Date(String(value).replace(" ", "T"));
        return Number.isNaN(date.getTime()) ? escapeHtml(value) : date.toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
    }

    function localDateTimeValue(offsetHours) {
        const date = new Date(Date.now() + (offsetHours || 0) * 3600000);
        return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    }

    function fullName(profile) {
        return [profile.navigator_name, profile.navigator_last_name].filter(Boolean).join(" ").trim() || "Navigator";
    }

    function pageHead(crumb, title, subtitle, action) {
        const notificationCount = (dashboard && dashboard.notifications || []).length;
        const utilities = `<button class="n-btn" data-open-calendar>Calendar</button><button class="n-btn" data-open-notifications>Notifications${notificationCount ? ` (${notificationCount})` : ""}</button>`;
        return `<div class="n-page-row"><div><div class="n-crumb">${escapeHtml(crumb)}</div><h1 class="n-title">${escapeHtml(title)}</h1><p class="n-subtitle">${escapeHtml(subtitle)}</p></div><div class="n-page-actions">${utilities}${action || ""}</div></div>`;
    }

    function empty(message) {
        return `<div class="n-card"><div class="n-empty">${escapeHtml(message)}</div></div>`;
    }

    function reportBadge(report) {
        const ready = report && report.report_status === "Generated";
        return `<span class="n-pill${ready ? " ready" : ""}">${ready ? "Ready" : escapeHtml((report && report.report_status) || "Waiting")}</span>`;
    }

    function docLink(doctype, name, label) {
        if (!name) return escapeHtml(label || "—");
        return `<a class="n-record-link" href="/app/${encodeURIComponent(doctype)}/${encodeURIComponent(name)}">${escapeHtml(label || name)}</a>`;
    }

    function viewLink(view, label) {
        return `<button type="button" class="n-record-button" data-view="${escapeHtml(view)}">${escapeHtml(label)}</button>`;
    }

    function assessmentResultButton(student, type, assessment) {
        if (!assessment || assessment.assessment_status !== "Completed") return `<span class="n-pill">${escapeHtml((assessment && assessment.assessment_status) || "Not Started")}</span>`;
        return `<button type="button" class="n-btn" data-assessment-result data-student="${escapeHtml(student)}" data-assessment-type="${escapeHtml(type)}">View result</button>`;
    }

    function searchableTable(tableHtml, placeholder, statusFilter) {
        const filter = statusFilter ? '<select class="n-search n-status-filter" data-table-status aria-label="Filter by status"><option value="">All statuses</option><option>Proposed</option><option>Confirmed</option><option>Scheduled</option><option>In Progress</option><option>Completed</option><option>Cancelled</option></select>' : "";
        return `<div class="n-table-group"><div class="n-table-tools">${filter}<input type="search" class="n-search" data-table-search placeholder="${escapeHtml(placeholder || "Search records…")}" aria-label="${escapeHtml(placeholder || "Search records")}"></div>${tableHtml}</div>`;
    }

    function renderStudentTable(includeReport) {
        const rows = dashboard.students || [];
        if (!rows.length) return empty("No students are currently assigned to you.");
        const table = `<div class="n-card n-table-wrap"><table class="n-table"><thead><tr><th>Student</th><th>Class</th><th>MI result</th><th>RIASEC result</th><th>Holland code</th>${includeReport ? "<th>Report</th>" : ""}<th>Sessions</th></tr></thead><tbody>${rows.map(function (row) {
            const student = row.student || {};
            const report = row.report || {};
            const studentName = student.full_name || student.name || "—";
            const studentClass = student.class ? `Class ${student.class}` : "—";
            const hollandCode = report.holland_code || "—";
            return `<tr><td>${docLink("student", student.name, studentName)}</td><td>${docLink("student", student.name, studentClass)}</td><td>${assessmentResultButton(student.name, "mi", row.mi)}</td><td>${assessmentResultButton(student.name, "riasec", row.riasec)}</td><td><strong>${docLink("career-report", report.name, hollandCode)}</strong></td>${includeReport ? `<td>${report.name ? `<a class="n-record-link" href="/app/career-report/${encodeURIComponent(report.name)}">${reportBadge(report)}</a>` : reportBadge(report)}</td>` : ""}<td>${viewLink("sessions", row.session_count || 0)}</td></tr>`;
        }).join("")}</tbody></table></div>`;
        return searchableTable(table, "Search students…");
    }

    function attentionCard(item, number) {
        return `<div class="n-attention"><span class="n-alert">${number || "!"}</span><div><strong>${escapeHtml(item.student_name)} — ${escapeHtml(item.message)}</strong><small>${item.assigned_on ? `Assigned ${formatDate(item.assigned_on)}` : "Ready for scheduling"}</small></div><button class="n-btn primary" data-new-session="${escapeHtml(item.student)}">Propose a time</button></div>`;
    }

    function renderHome() {
        const counts = dashboard.counts || {};
        const profile = dashboard.navigator || {};
        const attention = dashboard.attention_items || [];
        const attentionHtml = attention.length ? `<div class="n-card">${attention.map(function (item) { return attentionCard(item, "!"); }).join("")}</div>` : empty("Nothing needs your attention right now.");
        return pageHead("My work", `Welcome back, ${fullName(profile).split(/\s+/)[0]}`, `${counts.students || 0} students assigned to you. ${counts.sessions_logged || 0} session(s) logged so far.`)
            + `<div class="n-grid3"><button type="button" class="n-number n-clickable" data-view="students"><label>My Students</label><strong>${counts.students || 0}</strong><small>${profile.hours_per_month ? `of ${escapeHtml(profile.hours_per_month)} / month capacity` : "active caseload"}</small></button><button type="button" class="n-number n-clickable" data-view="sessions"><label>Sessions Logged</label><strong>${counts.sessions_logged || 0}</strong><small>all time</small></button><button type="button" class="n-number n-clickable" data-view="upcoming"><label>Upcoming</label><strong>${counts.upcoming || 0}</strong><small>scheduled or in progress</small></button></div>`
            + `<section class="n-section"><div class="n-section-title">Needs your attention</div>${attentionHtml}</section>`
            + `<section class="n-section"><div class="n-section-title">My students</div>${renderStudentTable(false)}</section>`;
    }

    function renderStudents() {
        return pageHead("My students", "My students", "Everyone currently assigned to you.") + `<section class="n-section">${renderStudentTable(true)}</section>`;
    }

    function sessionTable(sessions) {
        if (!sessions.length) return empty("No sessions found.");
        const table = `<div class="n-card n-table-wrap"><table class="n-table"><thead><tr><th>Student</th><th>Date</th><th>Mode</th><th>Status</th><th>Summary</th><th>Action</th></tr></thead><tbody>${sessions.map(function (session) {
            const status = session.status || "—";
            let action = "—";
            if (status === "Proposed" && session.proposed_by === "Student") {
                action = `<button class="n-btn primary" data-session-response="accept" data-session="${escapeHtml(session.name)}">Accept</button> <button class="n-btn" data-session-response="decline" data-session="${escapeHtml(session.name)}">Decline</button>`;
            } else if (status === "Proposed") {
                action = `<button class="n-btn" data-session-response="cancel" data-session="${escapeHtml(session.name)}">Cancel</button>`;
            } else if (status === "Confirmed" || status === "Scheduled") {
                action = `<button class="n-btn primary" data-session-status="start" data-session="${escapeHtml(session.name)}">Start</button> <button class="n-btn" data-session-status="cancel" data-session="${escapeHtml(session.name)}">Cancel</button>`;
            } else if (status === "In Progress") {
                action = `<button class="n-btn primary" data-log-session-id="${escapeHtml(session.name)}">Complete & Log</button> <button class="n-btn" data-session-status="cancel" data-session="${escapeHtml(session.name)}">Cancel</button>`;
            } else if (status === "Completed") {
                action = `<button class="n-btn" data-log-session-id="${escapeHtml(session.name)}">Edit log</button>`;
            }
            if (["Proposed", "Confirmed", "Scheduled", "In Progress"].includes(status)) {
                action += ` <button class="n-btn" data-reschedule-session="${escapeHtml(session.name)}">Reschedule</button>`;
            }
            const sessionUrl = session.name ? `/app/navigation-session/${encodeURIComponent(session.name)}` : "";
            const notes = plainText(session.discussion_notes);
            const summary = notes ? `${notes.slice(0, 80)}${notes.length > 80 ? "…" : ""}` : "—";
            return `<tr data-status="${escapeHtml(status.toLowerCase())}"><td>${docLink("student", session.student, session.student_name || session.student || "—")}</td><td>${docLink("navigation-session", session.name, formatDateTime(session.session_date))}</td><td>${sessionUrl ? `<a class="n-record-link" href="${sessionUrl}">${escapeHtml(session.session_mode || "—")}</a>` : escapeHtml(session.session_mode || "—")}</td><td>${sessionUrl ? `<a class="n-record-link" href="${sessionUrl}"><span class="n-pill ${escapeHtml(status.toLowerCase())}">${escapeHtml(status)}</span></a>` : `<span class="n-pill ${escapeHtml(status.toLowerCase())}">${escapeHtml(status)}</span>`}</td><td title="${escapeHtml(notes)}">${escapeHtml(summary)}</td><td>${action}</td></tr>`;
        }).join("")}</tbody></table></div>`;
        return searchableTable(table, "Search sessions…", true);
    }

    function renderUpcoming() {
        const attention = dashboard.attention_items || [];
        const scheduleRows = attention.length ? `<div class="n-card">${attention.map(function (item, index) { return attentionCard(item, index + 1); }).join("")}</div>` : empty("Every report-ready student has a session booked.");
        return pageHead("Sessions", "Upcoming sessions", "Proposed or confirmed sessions with your students.", '<button class="n-btn primary" data-new-session="">Propose a time</button>')
            + `<section class="n-section"><div class="n-section-title">Needs scheduling</div>${scheduleRows}</section>`
            + `<section class="n-section"><div class="n-section-title">Scheduled</div>${sessionTable(dashboard.upcoming_sessions || [])}</section>`;
    }

    function renderSessions() {
        return pageHead("Sessions", "Session log", "Every session you have logged, and whether it is complete.", '<button class="n-btn primary" data-log-session>Log a session</button>')
            + `<section class="n-section">${sessionTable(dashboard.sessions || [])}</section>`
            + '<div class="n-note">Log each completed conversation here. The record remains linked to you and the assigned student.</div>';
    }

    function renderReports() {
        const rows = (dashboard.students || []).filter(function (row) { return row.report; });
        if (!rows.length) return pageHead("Reports", "Student reports", "Career reports for everyone assigned to you.") + `<section class="n-section">${empty("No student reports are available yet.")}</section>`;
        const table = `<div class="n-card n-table-wrap"><table class="n-table"><thead><tr><th>Student</th><th>Holland code</th><th>Status</th><th>Action</th></tr></thead><tbody>${rows.map(function (row) {
            const report = row.report || {};
            const printUrl = `/printview?doctype=Career%20Report&name=${encodeURIComponent(report.name)}&format=Standard&no_letterhead=0`;
            const action = `<a class="n-btn" href="${escapeHtml(report.report_pdf || printUrl)}" target="_blank" rel="noopener">↓ PDF</a>`;
            return `<tr><td>${docLink("student", row.student.name, row.student.full_name || row.student.name)}</td><td><strong>${docLink("career-report", report.name, report.holland_code || "—")}</strong></td><td>${report.name ? `<a class="n-record-link" href="/app/career-report/${encodeURIComponent(report.name)}">${reportBadge(report)}</a>` : reportBadge(report)}</td><td>${action}</td></tr>`;
        }).join("")}</tbody></table></div>`;
        return pageHead("Reports", "Student reports", "Career reports for everyone assigned to you.") + `<section class="n-section">${searchableTable(table, "Search reports…")}</section>`;
    }

    function renderProfile() {
        const p = dashboard.navigator || {};
        return pageHead("My profile", "My profile", "Your navigator details, visible to admins and your assigned students.")
            + `<section class="n-section"><div class="n-card"><div class="n-card-head">Profile</div><div class="n-card-body"><dl class="n-kv"><dt>Name</dt><dd>${escapeHtml(fullName(p))}</dd><dt>City</dt><dd>${escapeHtml(p.city || "—")}</dd><dt>Works as</dt><dd>${escapeHtml(p.current_profession_designation || "—")}</dd><dt>Qualification</dt><dd>${escapeHtml(p.qualification || "—")}</dd><dt>Languages</dt><dd>${escapeHtml(p.languages || "—")}</dd><dt>Session mode</dt><dd>${escapeHtml(p.preferred_session_mode || "—")}</dd></dl><button class="n-btn" data-edit-profile>Edit</button></div></div></section>`
            + `<section class="n-section"><div class="n-card"><div class="n-card-head">Safeguarding</div><div class="n-card-body"><strong>Safeguarding declaration</strong><p class="n-subtitle">Acknowledged one-to-one contact guidelines with minors. &nbsp; ${p.safeguarding_declaration ? '<span class="n-pill ready">On file</span>' : '<span class="n-pill">Pending</span>'}</p></div></div></section>`;
    }

    function availabilityState() {
        const text = String((dashboard.navigator || {}).availability || "").toLowerCase();
        return { weekdays: /weekday|monday|tuesday|wednesday|thursday|friday/.test(text), weekends: /weekend|saturday|sunday/.test(text), online: /online|video|google meet|flexible|both/.test(text), inperson: /in-person|offline|campus|flexible|both/.test(text) };
    }

    function toggleRow(label, key, on) {
        return `<div class="n-toggle-row" data-toggle-row="${escapeHtml(key)}"><strong>${escapeHtml(label)}</strong><button type="button" class="n-switch${on ? " on" : ""}" data-toggle="${escapeHtml(key)}" aria-pressed="${on ? "true" : "false"}" aria-label="Toggle ${escapeHtml(label)}"></button></div>`;
    }

    function renderAvailability() {
        const p = dashboard.navigator || {};
        const state = availabilityState();
        const assigned = (dashboard.counts || {}).students || 0;
        const capacity = Number(p.hours_per_month || 0);
        const percent = capacity ? Math.min(100, assigned / capacity * 100) : 0;
        return pageHead("My account", "Availability & capacity", "How much time you can offer, and when.")
            + `<section class="n-section"><div class="n-card"><div class="n-card-head">Monthly capacity</div><div class="n-card-body"><p class="n-subtitle">How many students can you commit to per month?</p><div class="n-capacity"><input id="n-capacity" type="number" min="0" max="100" value="${escapeHtml(capacity)}"><span>students / month</span></div><div style="margin-top:16px;display:flex;justify-content:space-between"><strong>Currently assigned</strong><strong>${assigned} / ${capacity || "—"}</strong></div><div class="n-progress"><span style="width:${percent}%"></span></div><div style="margin-top:14px"><button class="n-btn primary" data-save-availability>Save</button></div></div></div></section>`
            + `<section class="n-section"><div class="n-card"><div class="n-card-head">When you meet</div><div class="n-card-body">${toggleRow("Weekdays", "weekdays", state.weekdays)}${toggleRow("Weekends", "weekends", state.weekends)}${toggleRow("Online sessions", "online", state.online)}${toggleRow("In-person (on campus)", "inperson", state.inperson)}</div></div></section>`;
    }

    function renderResources() {
        const resources = [
            ["Navigator handbook", "Session preparation, boundaries, communication rules and the complete navigator workflow."],
            ["Reading a career report", "Use MI strengths and the RIASEC Holland code as discussion directions, not final career decisions."],
            ["Safeguarding guidelines", "Keep guardian consent and approved communication channels in place for every interaction with a minor."],
            ["Session notes template", "Capture the date, discussion summary, student questions, action items and any follow-up date."],
        ];
        return pageHead("My account", "Programme resources", "Guides and references for navigators.") + `<section class="n-section"><div class="n-card">${resources.map(function (item) { return `<button class="n-resource" data-resource><span class="n-resource-title"><strong>${escapeHtml(item[0])}</strong><span class="n-chevron">›</span></span><span class="n-resource-detail">${escapeHtml(item[1])}</span></button>`; }).join("")}</div></section>`;
    }

    const views = { home: renderHome, students: renderStudents, upcoming: renderUpcoming, sessions: renderSessions, reports: renderReports, profile: renderProfile, availability: renderAvailability, resources: renderResources };

    function showView(view) {
        currentView = views[view] ? view : "home";
        document.querySelectorAll("[data-view]").forEach(function (button) {
            const isActive = button.dataset.view === currentView;
            button.classList.toggle("active", isActive);
            if (isActive) button.setAttribute("aria-current", "page");
            else button.removeAttribute("aria-current");
        });
        document.getElementById("n-content").innerHTML = views[currentView]();
        if (window.location.hash !== `#${currentView}`) {
            history.replaceState(null, "", `#${currentView}`);
            window.dispatchEvent(new HashChangeEvent("hashchange"));
        }
        window.scrollTo({ top: 0, behavior: "auto" });
    }

    function renderShell(view) {
        const profile = dashboard.navigator || {};
        const name = fullName(profile);
        const counts = dashboard.counts || {};
        document.getElementById("n-header-name").textContent = name;
        document.getElementById("n-avatar").textContent = name.split(/\s+/).map(function (part) { return part.charAt(0); }).join("").slice(0, 2).toUpperCase();
        document.getElementById("n-header-role").textContent = `Navigator · ${counts.students || 0} student${counts.students === 1 ? "" : "s"}`;
        document.getElementById("n-case-count").textContent = counts.students || 0;
        document.getElementById("n-session-count").textContent = counts.sessions_logged || 0;
        showView(view || window.location.hash.slice(1) || "home");
    }

    function call(method, args, options) {
        return frappe.call(Object.assign({ method: method, args: args || {} }, options || {})).then(function (response) { return response.message; });
    }

    function loadDashboard(view) {
        return call("jcnp_management.api.get_navigator_dashboard").then(function (data) {
            if (!data || data.success === false) throw new Error("No dashboard data returned");
            dashboard = data;
            renderShell(view);
            if (data.notifications && data.notifications.length) toast(data.notifications[0].subject || "You have a new session notification.");
        });
    }

    function toast(message, isError) {
        document.querySelectorAll(".n-toast").forEach(function (item) { item.remove(); });
        const node = document.createElement("div");
        node.className = `n-toast${isError ? " error" : ""}`;
        node.textContent = message;
        document.body.appendChild(node);
        window.setTimeout(function () { node.remove(); }, 3500);
    }

    function errorMessage(error) {
        return (error && (error.message || error.exc_type)) || "Something went wrong. Please try again.";
    }

    function openModal(title, body) {
        closeModal();
        document.body.insertAdjacentHTML("beforeend", `<div class="n-modal-backdrop"><div class="n-modal" role="dialog" aria-modal="true"><div class="n-modal-head"><h2>${escapeHtml(title)}</h2><button class="n-modal-close" data-close-modal aria-label="Close">×</button></div><div class="n-modal-body">${body}</div></div></div>`);
    }

    function closeModal() {
        const modal = document.querySelector(".n-modal-backdrop");
        if (modal) modal.remove();
    }

    function studentOptions(selected) {
        return (dashboard.students || []).map(function (row) {
            const student = row.student || {};
            return `<option value="${escapeHtml(student.name)}"${student.name === selected ? " selected" : ""}>${escapeHtml(student.full_name || student.name)}</option>`;
        }).join("");
    }

    function openSessionModal(student, completed, existingSession) {
        const rescheduling = Boolean(existingSession);
        const selectedMode = (existingSession && existingSession.session_mode) || "Online";
        const modeOptions = ["Online", "Video Call", "Phone", "Offline"].map(function (mode) { return `<option${mode === selectedMode ? " selected" : ""}>${mode}</option>`; }).join("");
        const dateValue = existingSession ? String(existingSession.session_date || "").replace(" ", "T").slice(0, 16) : localDateTimeValue(completed ? 0 : 24);
        const studentField = rescheduling ? `<input type="hidden" name="session" value="${escapeHtml(existingSession.name)}"><div class="n-field full"><label>Student</label><input value="${escapeHtml(existingSession.student_name || existingSession.student)}" disabled></div>` : `<div class="n-field full"><label>Student *</label><select name="student" required><option value="">Select student</option>${studentOptions(student)}</select></div>`;
        const recordType = rescheduling ? "" : `<div class="n-field full"><label>Record type *</label><select name="status" required><option${completed ? "" : " selected"}>Proposed</option><option${completed ? " selected" : ""}>Completed</option></select></div><div class="n-field full"><label>Discussion notes</label><textarea name="discussion_notes" placeholder="What was discussed and agreed?"></textarea></div>`;
        const body = `<form id="n-session-form" data-rescheduling="${rescheduling ? "1" : "0"}"><div class="n-form-grid">${studentField}<div class="n-field"><label>Session date & time *</label><input name="session_date" type="datetime-local" value="${escapeHtml(dateValue)}" required></div><div class="n-field"><label>Mode *</label><select name="session_mode" required>${modeOptions}</select></div>${recordType}</div><div class="n-modal-actions"><button type="button" class="n-btn" data-close-modal>Cancel</button><button class="n-btn primary" type="submit">${rescheduling ? "Send new time" : completed ? "Save session" : "Propose session"}</button></div></form>`;
        openModal(rescheduling ? "Reschedule session" : completed ? "Log a session" : "Propose a session", body);
    }

    function openSessionLogModal(existingSession) {
        const editing = Boolean(existingSession);
        const selectedMode = (existingSession && existingSession.session_mode) || "Online";
        const modeOptions = ["Online", "Video Call", "Phone", "Offline"].map(function (mode) { return `<option${mode === selectedMode ? " selected" : ""}>${mode}</option>`; }).join("");
        const dateValue = editing ? String(existingSession.session_date || "").replace(" ", "T").slice(0, 16) : localDateTimeValue(0);
        const studentField = editing
            ? `<input type="hidden" name="session" value="${escapeHtml(existingSession.name)}"><div class="n-field full"><label>Student</label><input value="${escapeHtml(existingSession.student_name || existingSession.student)}" disabled></div>`
            : `<div class="n-field full"><label>Student *</label><select name="student" required><option value="">Select student</option>${studentOptions("")}</select></div>`;
        const body = `<form id="n-session-log-form"><div class="n-form-grid">${studentField}<div class="n-field"><label>Session date & time *</label><input name="session_date" type="datetime-local" value="${escapeHtml(dateValue)}" required></div><div class="n-field"><label>Mode *</label><select name="session_mode" required>${modeOptions}</select></div><div class="n-field full"><label>Discussion notes *</label><textarea name="discussion_notes" maxlength="5000" required placeholder="What was discussed and agreed?">${escapeHtml(plainText(existingSession && existingSession.discussion_notes))}</textarea></div><div class="n-field full"><label>Action items</label><textarea name="action_items" maxlength="3000" placeholder="Agreed next steps">${escapeHtml(existingSession && existingSession.action_items)}</textarea></div><div class="n-field full"><label>Navigator remarks</label><textarea name="navigator_remarks" maxlength="1000" placeholder="Private programme remarks">${escapeHtml(existingSession && existingSession.navigator_remarks)}</textarea></div></div><div class="n-modal-actions"><button type="button" class="n-btn" data-close-modal>Cancel</button><button class="n-btn primary" type="submit">${editing ? "Update log" : "Save log"}</button></div></form>`;
        openModal(editing ? "Edit session log" : "Log completed session", body);
    }

    function profileInput(name, label, value, full) {
        return `<div class="n-field${full ? " full" : ""}"><label>${escapeHtml(label)}</label><input name="${name}" value="${escapeHtml(value || "")}"></div>`;
    }

    function openProfileModal() {
        const p = dashboard.navigator || {};
        const body = `<form id="n-profile-form"><div class="n-form-grid">${profileInput("navigator_name", "First Name *", p.navigator_name)}${profileInput("navigator_last_name", "Last Name", p.navigator_last_name)}${profileInput("city", "City *", p.city)}${profileInput("mobile_number", "Mobile Number", p.mobile_number)}${profileInput("current_profession_designation", "Current Profession / Designation", p.current_profession_designation, true)}${profileInput("industry_sector", "Industry / Sector", p.industry_sector)}${profileInput("qualification", "Qualification", p.qualification)}${profileInput("specialization", "Specialization", p.specialization, true)}${profileInput("languages", "Languages", p.languages, true)}${profileInput("preferred_student_age_group", "Preferred Student Age Group", p.preferred_student_age_group)}${profileInput("preferred_session_mode", "Preferred Session Mode", p.preferred_session_mode)}${profileInput("preferred_session_time", "Preferred Session Time", p.preferred_session_time, true)}</div><div class="n-modal-actions"><button type="button" class="n-btn" data-close-modal>Cancel</button><button class="n-btn primary" type="submit">Save profile</button></div></form>`;
        openModal("Edit profile", body);
    }

    function openNotificationsModal() {
        const notifications = dashboard.notifications || [];
        const items = notifications.length ? notifications.map(function (item) {
            return `<a class="n-notification" href="${escapeHtml(item.link || "/desk/navigator-dashboard#upcoming")}"><strong>${escapeHtml(item.subject || "JCNP update")}</strong><span>${escapeHtml(item.email_content || "Open session details")}</span></a>`;
        }).join("") : '<div class="n-empty">You are all caught up.</div>';
        const action = notifications.length ? '<div class="n-modal-actions"><button type="button" class="n-btn" data-close-modal>Close</button><button type="button" class="n-btn primary" data-mark-notifications>Mark all as read</button></div>' : '<div class="n-modal-actions"><button type="button" class="n-btn" data-close-modal>Close</button></div>';
        openModal("Notifications", items + action);
    }

    function openAssessmentResult(student, type) {
        openModal(`${type === "mi" ? "MI" : "RIASEC"} result`, '<div class="n-loading">Loading assessment result…</div>');
        call("jcnp_management.api.get_assessment_result", { student: student, assessment_type: type }).then(function (result) {
            const domains = (result.domains || []).map(function (item, index) {
                const percentage = Math.max(0, Math.min(100, Number(item.percentage) || 0));
                return `<div class="n-result-row"><div><strong>${escapeHtml(item.name)}</strong>${index === 0 ? '<span class="n-pill ready">Top</span>' : ""}<span>${escapeHtml(percentage.toFixed(0))}%</span></div><div class="n-progress"><span style="width:${percentage}%"></span></div></div>`;
            }).join("");
            const responses = (result.responses || []).length ? `<details class="n-result-responses"><summary>View ${result.responses.length} responses</summary>${result.responses.map(function (item) { return `<div><span>${escapeHtml(item.question_no)}. ${escapeHtml(item.question || item.domain)}</span><strong>${escapeHtml(item.score || "—")} / 4</strong></div>`; }).join("")}</details>` : '<div class="n-note">This imported result contains domain scores only.</div>';
            openModal(`${type === "mi" ? "MI" : "RIASEC"} result · ${result.student_name}`, `<div class="n-result-summary"><strong>${escapeHtml(result.summary || "Completed")}</strong><span>${escapeHtml(result.profile_band || "")} · ${formatDate(result.completed_on)}</span></div><div class="n-results">${domains}</div>${responses}<div class="n-modal-actions"><button type="button" class="n-btn" data-close-modal>Close</button></div>`);
        }).catch(function (error) { closeModal(); toast(errorMessage(error), true); });
    }

    function formValues(form) {
        const values = {};
        new FormData(form).forEach(function (value, key) { values[key] = value; });
        return values;
    }

    function saveForm(form, method, successMessage, view) {
        const submit = form.querySelector('[type="submit"]');
        const values = formValues(form);
        submit.classList.add("n-saving");
        call(method, values).then(function () {
            closeModal();
            toast(successMessage);
            return loadDashboard(view);
        }).catch(function (error) {
            submit.classList.remove("n-saving");
            toast(errorMessage(error), true);
        });
    }

    function saveAvailability(button, options) {
        options = options || {};
        if (availabilitySaving) return;
        availabilitySaving = true;
        const labels = { weekdays: "Weekdays", weekends: "Weekends", online: "Online sessions", inperson: "In-person (on campus)" };
        const selected = [];
        document.querySelectorAll("[data-toggle].on").forEach(function (toggle) { selected.push(labels[toggle.dataset.toggle]); });
        button.classList.add("n-saving");
        const controls = document.querySelectorAll("[data-toggle], [data-save-availability]");
        controls.forEach(function (control) { control.disabled = true; });
        call("jcnp_management.api.update_navigator_availability", { hours_per_month: document.getElementById("n-capacity").value, availability: selected.join(", ") }, { silent: true }).then(function () {
            toast(options.toggle ? "Availability updated." : "Availability saved.");
            return loadDashboard("availability");
        }).catch(function (error) {
            availabilitySaving = false;
            button.classList.remove("n-saving");
            controls.forEach(function (control) { control.disabled = false; });
            if (options.toggle) {
                button.classList.toggle("on");
                button.setAttribute("aria-pressed", button.classList.contains("on") ? "true" : "false");
            }
            toast(errorMessage(error), true);
        }).finally(function () {
            availabilitySaving = false;
        });
    }

    function showError(error) {
        console.error("Navigator dashboard error:", error);
        document.getElementById("n-content").innerHTML = '<div class="n-error"><strong>Unable to load navigator dashboard.</strong><p>Please try again or contact your JCNP administrator.</p><button type="button" class="n-btn" data-retry-dashboard>Try again</button></div>';
    }

    document.addEventListener("click", function (event) {
        const viewButton = event.target.closest("[data-view]");
        if (viewButton && dashboard) showView(viewButton.dataset.view);
        if (event.target.closest("[data-open-calendar]")) window.location.assign("/desk/navigation-session/view/calendar/default");
        if (event.target.closest("[data-open-notifications]") && dashboard) openNotificationsModal();
        const resultButton = event.target.closest("[data-assessment-result]");
        if (resultButton && dashboard) openAssessmentResult(resultButton.dataset.student, resultButton.dataset.assessmentType);
        if (event.target.closest("[data-mark-notifications]") && dashboard) {
            const names = (dashboard.notifications || []).map(function (item) { return item.name; });
            call("jcnp_management.api.mark_portal_notifications_read", { notifications: names }).then(function () {
                dashboard.notifications = [];
                closeModal();
                toast("Notifications marked as read.");
                showView(currentView);
            }).catch(function (error) { toast(errorMessage(error), true); });
        }
        if (event.target.closest("[data-retry-dashboard]")) {
            document.getElementById("n-content").innerHTML = '<div class="n-loading">Loading your navigator workspace…</div>';
            loadDashboard(currentView).catch(showError);
        }
        const newSession = event.target.closest("[data-new-session]");
        if (newSession && dashboard) openSessionModal(newSession.dataset.newSession, false);
        if (event.target.closest("[data-log-session]") && dashboard) openSessionLogModal(null);
        const editLogButton = event.target.closest("[data-log-session-id]");
        if (editLogButton && dashboard) {
            const session = (dashboard.sessions || []).find(function (item) { return item.name === editLogButton.dataset.logSessionId; });
            if (session) openSessionLogModal(session);
        }
        const rescheduleButton = event.target.closest("[data-reschedule-session]");
        if (rescheduleButton && dashboard) {
            const session = (dashboard.sessions || []).find(function (item) { return item.name === rescheduleButton.dataset.rescheduleSession; });
            if (session) openSessionModal(session.student, false, session);
        }
        if (event.target.closest("[data-edit-profile]") && dashboard) openProfileModal();
        const toggleRow = event.target.closest("[data-toggle-row]");
        const toggle = event.target.closest("[data-toggle]") || (toggleRow && toggleRow.querySelector("[data-toggle]"));
        if (toggle) {
            toggle.classList.toggle("on");
            toggle.setAttribute("aria-pressed", toggle.classList.contains("on") ? "true" : "false");
            saveAvailability(toggle, { toggle: true });
        }
        const resource = event.target.closest("[data-resource]");
        if (resource) resource.classList.toggle("open");
        const saveButton = event.target.closest("[data-save-availability]");
        if (saveButton) saveAvailability(saveButton);
        const responseButton = event.target.closest("[data-session-response]");
        if (responseButton) {
            const action = responseButton.dataset.sessionResponse;
            frappe.confirm(`Are you sure you want to ${escapeHtml(action)} this session proposal?`, function () {
                responseButton.disabled = true;
                call("jcnp_management.api.respond_navigator_session", {
                    session: responseButton.dataset.session,
                    action: action
                }).then(function () {
                    toast("Session proposal updated.");
                    return loadDashboard(currentView);
                }).catch(function (error) {
                    responseButton.disabled = false;
                    toast(errorMessage(error), true);
                });
            });
        }
        const statusButton = event.target.closest("[data-session-status]");
        if (statusButton) {
            const action = statusButton.dataset.sessionStatus;
            frappe.confirm(`Are you sure you want to ${escapeHtml(action)} this counselling session?`, function () {
                statusButton.disabled = true;
                call("jcnp_management.api.update_navigator_session_status", {
                    session: statusButton.dataset.session,
                    action: action
                }).then(function () {
                    const resultLabel = { start: "started", complete: "completed", cancel: "cancelled" }[action] || "updated";
                    toast(`Session ${resultLabel}.`);
                    return loadDashboard(currentView);
                }).catch(function (error) {
                    statusButton.disabled = false;
                    toast(errorMessage(error), true);
                });
            });
        }
        if (event.target.closest("[data-close-modal]") || event.target.classList.contains("n-modal-backdrop")) closeModal();
    });

    document.addEventListener("submit", function (event) {
        if (event.target.id === "n-session-form") {
            event.preventDefault();
            const rescheduling = event.target.dataset.rescheduling === "1";
            saveForm(event.target, rescheduling ? "jcnp_management.api.reschedule_navigator_session" : "jcnp_management.api.save_navigator_session", rescheduling ? "New session time proposed." : "Session saved.", "sessions");
        }
        if (event.target.id === "n-session-log-form") {
            event.preventDefault();
            saveForm(event.target, "jcnp_management.api.save_navigator_session_log", event.target.elements.session ? "Session log updated." : "Session logged.", "sessions");
        }
        if (event.target.id === "n-profile-form") {
            event.preventDefault();
            saveForm(event.target, "jcnp_management.api.update_navigator_profile", "Profile updated.", "profile");
        }
    });

    function filterTable(control) {
        const group = control.closest(".n-table-group");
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

    document.addEventListener("keydown", function (event) { if (event.key === "Escape") closeModal(); });
    document.getElementById("n-logout").addEventListener("click", function () { frappe.call({ method: "logout" }).then(function () { window.location.replace("/jcnp-login"); }); });
    window.addEventListener("hashchange", function () {
        if (dashboard) showView(window.location.hash.slice(1) || "home");
    });
    if (typeof frappe.ready === "function") frappe.ready(function () { loadDashboard().catch(showError); });
    else loadDashboard().catch(showError);
})();
