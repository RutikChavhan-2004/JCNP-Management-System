(function () {
    "use strict";

    let dashboard = null;
    let currentView = "home";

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

    function localDateTimeValue(offsetHours) {
        const date = new Date(Date.now() + (offsetHours || 0) * 3600000);
        return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    }

    function fullName(profile) {
        return [profile.navigator_name, profile.navigator_last_name].filter(Boolean).join(" ").trim() || "Navigator";
    }

    function pageHead(crumb, title, subtitle, action) {
        return `<div class="n-page-row"><div><div class="n-crumb">${escapeHtml(crumb)}</div><h1 class="n-title">${escapeHtml(title)}</h1><p class="n-subtitle">${escapeHtml(subtitle)}</p></div>${action ? `<div class="n-page-actions">${action}</div>` : ""}</div>`;
    }

    function empty(message) {
        return `<div class="n-card"><div class="n-empty">${escapeHtml(message)}</div></div>`;
    }

    function reportBadge(report) {
        const ready = report && report.report_status === "Generated";
        return `<span class="n-pill${ready ? " ready" : ""}">${ready ? "Ready" : escapeHtml((report && report.report_status) || "Waiting")}</span>`;
    }

    function renderStudentTable(includeReport) {
        const rows = dashboard.students || [];
        if (!rows.length) return empty("No students are currently assigned to you.");
        return `<div class="n-card n-table-wrap"><table class="n-table"><thead><tr><th>Student</th><th>Class</th><th>Holland code</th>${includeReport ? "<th>Report</th>" : ""}<th>Sessions</th></tr></thead><tbody>${rows.map(function (row) {
            const student = row.student || {};
            const report = row.report || {};
            return `<tr><td>${escapeHtml(student.full_name || student.name || "—")}</td><td>${escapeHtml(student.class ? `Class ${student.class}` : "—")}</td><td><strong>${escapeHtml(report.holland_code || "—")}</strong></td>${includeReport ? `<td>${reportBadge(report)}</td>` : ""}<td>${escapeHtml(row.session_count || 0)}</td></tr>`;
        }).join("")}</tbody></table></div>`;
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
            + `<div class="n-grid3"><div class="n-number"><label>My Students</label><strong>${counts.students || 0}</strong><small>${profile.hours_per_month ? `of ${escapeHtml(profile.hours_per_month)} / month capacity` : "active caseload"}</small></div><div class="n-number"><label>Sessions Logged</label><strong>${counts.sessions_logged || 0}</strong><small>all time</small></div><div class="n-number"><label>Upcoming</label><strong>${counts.upcoming || 0}</strong><small>scheduled or in progress</small></div></div>`
            + `<section class="n-section"><div class="n-section-title">Needs your attention</div>${attentionHtml}</section>`
            + `<section class="n-section"><div class="n-section-title">My students</div>${renderStudentTable(false)}</section>`;
    }

    function renderStudents() {
        return pageHead("My students", "My students", "Everyone currently assigned to you.") + `<section class="n-section">${renderStudentTable(true)}</section>`;
    }

    function sessionTable(sessions) {
        if (!sessions.length) return empty("No sessions found.");
        return `<div class="n-card n-table-wrap"><table class="n-table"><thead><tr><th>Student</th><th>Date</th><th>Mode</th><th>Status</th></tr></thead><tbody>${sessions.map(function (session) {
            const status = session.status || "—";
            return `<tr><td>${escapeHtml(session.student_name || session.student || "—")}</td><td>${formatDate(session.session_date)}</td><td>${escapeHtml(session.session_mode || "—")}</td><td><span class="n-pill ${escapeHtml(status.toLowerCase())}">${escapeHtml(status)}</span></td></tr>`;
        }).join("")}</tbody></table></div>`;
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
            const action = report.report_pdf ? `<a class="n-btn" href="${escapeHtml(report.report_pdf)}" target="_blank" rel="noopener">↓ PDF</a>` : "—";
            return `<tr><td>${escapeHtml(row.student.full_name || row.student.name)}</td><td><strong>${escapeHtml(report.holland_code || "—")}</strong></td><td>${reportBadge(report)}</td><td>${action}</td></tr>`;
        }).join("")}</tbody></table></div>`;
        return pageHead("Reports", "Student reports", "Career reports for everyone assigned to you.") + `<section class="n-section">${table}</section>`;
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
        return `<div class="n-toggle-row"><strong>${escapeHtml(label)}</strong><button type="button" class="n-switch${on ? " on" : ""}" data-toggle="${escapeHtml(key)}" aria-pressed="${on ? "true" : "false"}" aria-label="Toggle ${escapeHtml(label)}"></button></div>`;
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
        document.querySelectorAll("[data-view]").forEach(function (button) { button.classList.toggle("active", button.dataset.view === currentView); });
        document.getElementById("n-content").innerHTML = views[currentView]();
        if (window.location.hash !== `#${currentView}`) history.replaceState(null, "", `#${currentView}`);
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

    function call(method, args) {
        return frappe.call({ method: method, args: args || {} }).then(function (response) { return response.message; });
    }

    function loadDashboard(view) {
        return call("jcnp_management.api.get_navigator_dashboard").then(function (data) {
            if (!data || data.success === false) throw new Error("No dashboard data returned");
            dashboard = data;
            renderShell(view);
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

    function openSessionModal(student, completed) {
        const body = `<form id="n-session-form"><div class="n-form-grid"><div class="n-field full"><label>Student *</label><select name="student" required><option value="">Select student</option>${studentOptions(student)}</select></div><div class="n-field"><label>Session date & time *</label><input name="session_date" type="datetime-local" value="${localDateTimeValue(completed ? 0 : 24)}" required></div><div class="n-field"><label>Mode *</label><select name="session_mode" required><option>Online</option><option>Video Call</option><option>Phone</option><option>Offline</option></select></div><div class="n-field full"><label>Status *</label><select name="status" required><option${completed ? "" : " selected"}>Scheduled</option><option>In Progress</option><option${completed ? " selected" : ""}>Completed</option></select></div><div class="n-field full"><label>Discussion notes</label><textarea name="discussion_notes" placeholder="What was discussed and agreed?"></textarea></div><div class="n-field"><label><input name="follow_up_required" type="checkbox"> Follow-up required</label></div><div class="n-field"><label>Follow-up date</label><input name="follow_up_date" type="date"></div></div><div class="n-modal-actions"><button type="button" class="n-btn" data-close-modal>Cancel</button><button class="n-btn primary" type="submit">${completed ? "Save session" : "Propose session"}</button></div></form>`;
        openModal(completed ? "Log a session" : "Propose a session", body);
    }

    function profileInput(name, label, value, full) {
        return `<div class="n-field${full ? " full" : ""}"><label>${escapeHtml(label)}</label><input name="${name}" value="${escapeHtml(value || "")}"></div>`;
    }

    function openProfileModal() {
        const p = dashboard.navigator || {};
        const body = `<form id="n-profile-form"><div class="n-form-grid">${profileInput("navigator_name", "First Name *", p.navigator_name)}${profileInput("navigator_last_name", "Last Name", p.navigator_last_name)}${profileInput("city", "City *", p.city)}${profileInput("mobile_number", "Mobile Number", p.mobile_number)}${profileInput("current_profession_designation", "Current Profession / Designation", p.current_profession_designation, true)}${profileInput("industry_sector", "Industry / Sector", p.industry_sector)}${profileInput("qualification", "Qualification", p.qualification)}${profileInput("specialization", "Specialization", p.specialization, true)}${profileInput("languages", "Languages", p.languages, true)}${profileInput("preferred_student_age_group", "Preferred Student Age Group", p.preferred_student_age_group)}${profileInput("preferred_session_mode", "Preferred Session Mode", p.preferred_session_mode)}${profileInput("preferred_session_time", "Preferred Session Time", p.preferred_session_time, true)}</div><div class="n-modal-actions"><button type="button" class="n-btn" data-close-modal>Cancel</button><button class="n-btn primary" type="submit">Save profile</button></div></form>`;
        openModal("Edit profile", body);
    }

    function formValues(form) {
        const values = {};
        new FormData(form).forEach(function (value, key) { values[key] = value; });
        return values;
    }

    function saveForm(form, method, successMessage, view) {
        const submit = form.querySelector('[type="submit"]');
        const values = formValues(form);
        if (form.id === "n-session-form") values.follow_up_required = form.follow_up_required.checked ? 1 : 0;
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

    function saveAvailability(button) {
        const labels = { weekdays: "Weekdays", weekends: "Weekends", online: "Online sessions", inperson: "In-person (on campus)" };
        const selected = [];
        document.querySelectorAll("[data-toggle].on").forEach(function (toggle) { selected.push(labels[toggle.dataset.toggle]); });
        button.classList.add("n-saving");
        call("jcnp_management.api.update_navigator_availability", { hours_per_month: document.getElementById("n-capacity").value, availability: selected.join(", ") }).then(function () {
            toast("Availability saved.");
            return loadDashboard("availability");
        }).catch(function (error) {
            button.classList.remove("n-saving");
            toast(errorMessage(error), true);
        });
    }

    function showError(error) {
        console.error("Navigator dashboard error:", error);
        document.getElementById("n-content").innerHTML = '<div class="n-error"><strong>Unable to load navigator dashboard.</strong><p>Please refresh the page or contact your JCNP administrator.</p></div>';
    }

    document.addEventListener("click", function (event) {
        const viewButton = event.target.closest("[data-view]");
        if (viewButton && dashboard) showView(viewButton.dataset.view);
        const newSession = event.target.closest("[data-new-session]");
        if (newSession && dashboard) openSessionModal(newSession.dataset.newSession, false);
        if (event.target.closest("[data-log-session]") && dashboard) openSessionModal("", true);
        if (event.target.closest("[data-edit-profile]") && dashboard) openProfileModal();
        const toggle = event.target.closest("[data-toggle]");
        if (toggle) {
            toggle.classList.toggle("on");
            toggle.setAttribute("aria-pressed", toggle.classList.contains("on") ? "true" : "false");
        }
        const resource = event.target.closest("[data-resource]");
        if (resource) resource.classList.toggle("open");
        const saveButton = event.target.closest("[data-save-availability]");
        if (saveButton) saveAvailability(saveButton);
        if (event.target.closest("[data-close-modal]") || event.target.classList.contains("n-modal-backdrop")) closeModal();
    });

    document.addEventListener("submit", function (event) {
        if (event.target.id === "n-session-form") {
            event.preventDefault();
            saveForm(event.target, "jcnp_management.api.save_navigator_session", "Session saved.", "sessions");
        }
        if (event.target.id === "n-profile-form") {
            event.preventDefault();
            saveForm(event.target, "jcnp_management.api.update_navigator_profile", "Profile updated.", "profile");
        }
    });

    document.addEventListener("keydown", function (event) { if (event.key === "Escape") closeModal(); });
    document.getElementById("n-logout").addEventListener("click", function () { frappe.call({ method: "logout" }).then(function () { window.location.replace("/jcnp-login"); }); });
    frappe.ready(function () { loadDashboard().catch(showError); });
})();
