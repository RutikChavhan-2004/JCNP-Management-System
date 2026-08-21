(function () {
    "use strict";

    function setText(id, value) {
        const element = document.getElementById(id);
        if (element) element.textContent = value || "—";
    }

    function formatPercent(value) {
        const number = Number(value);
        return Number.isFinite(number) ? `${Math.round(number)}%` : "—";
    }

    function formatDate(value) {
        if (!value) return "";
        const date = new Date(String(value).replace(" ", "T"));
        return Number.isNaN(date.getTime())
            ? String(value)
            : date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
    }

    function fullNavigatorName(navigator) {
        if (!navigator) return "";
        return [navigator.navigator_name, navigator.navigator_last_name].filter(Boolean).join(" ").trim();
    }

    function renderRankedList(id, items) {
        const list = document.getElementById(id);
        if (!list) return;
        list.replaceChildren();

        if (!items || !items.length) {
            const empty = document.createElement("li");
            empty.className = "empty";
            empty.textContent = "Complete this assessment to see your results.";
            list.appendChild(empty);
            return;
        }

        items.forEach(function (item, index) {
            const row = document.createElement("li");
            row.className = "rank-item";

            const top = document.createElement("div");
            top.className = "rank-top";

            const name = document.createElement("strong");
            name.textContent = item.name || "—";

            const band = document.createElement("span");
            band.className = "band";
            band.textContent = index === 0 ? "Top" : `#${index + 1}`;

            const score = document.createElement("span");
            score.className = "rank-score";
            score.textContent = formatPercent(item.percentage);

            const track = document.createElement("div");
            track.className = "score-track";
            const fill = document.createElement("div");
            fill.className = "score-fill";
            fill.style.width = `${Math.max(0, Math.min(100, Number(item.percentage) || 0))}%`;
            track.appendChild(fill);
            top.append(name, band, score);
            row.append(top, track);
            list.appendChild(row);
        });
    }

    function stepDetail(step, data) {
        if (step.key === "registration") {
            const date = formatDate(data.student && data.student.creation);
            return date ? `Confirmed ${date}` : "Confirmed";
        }
        if (step.key === "mi" || step.key === "riasec") {
            const count = Number(step.question_count || 0);
            if (step.complete) return `${count} question${count === 1 ? "" : "s"} · Assessment completed`;
            return step.status || "Not Started";
        }
        if (step.key === "career_profile") {
            return step.complete ? "Assessment profile ready" : "Complete both assessments";
        }
        if (step.key === "navigator") {
            const name = fullNavigatorName(data.navigator);
            return name ? name : "Waiting for navigator assignment";
        }
        if (step.key === "first_session") {
            const session = data.sessions && data.sessions[0];
            if (!session) return "Not yet scheduled";
            return `${session.status || "Scheduled"}${session.session_date ? ` · ${formatDate(session.session_date)}` : ""}`;
        }
        return step.status || "Pending";
    }

    function renderProgress(data) {
        const progress = data.assessment_progress || {};
        const steps = progress.steps || [];
        const list = document.getElementById("progress-list");
        if (!list) return;
        list.replaceChildren();

        steps.forEach(function (step, index) {
            const row = document.createElement("div");
            row.className = `progress-row${step.complete ? " complete" : ""}`;

            const marker = document.createElement("span");
            marker.className = "step-mark";
            marker.textContent = step.complete ? "✓" : String(index + 1);

            const copy = document.createElement("div");
            const title = document.createElement("strong");
            title.textContent = step.label;
            const detail = document.createElement("small");
            detail.textContent = stepDetail(step, data);
            copy.append(title, detail);

            const action = document.createElement("a");
            action.className = "step-action";
            if (step.key === "mi") {
                action.href = "/mi-assessment";
                action.textContent = step.complete ? "View results" : "Start";
            } else if (step.key === "riasec") {
                action.href = "/riasec-assessment";
                action.textContent = step.complete ? "View results" : "Start";
            } else if (step.key === "career_profile") {
                action.href = "#career-profile";
                action.textContent = step.complete ? "Open" : "Pending";
            } else if (step.key === "navigator") {
                action.href = "#navigator";
                action.classList.add("button");
                action.textContent = data.navigator ? "Contact" : "Pending";
            } else {
                action.href = "#sessions";
                action.textContent = step.complete ? "View" : "";
            }
            row.append(marker, copy, action);
            list.appendChild(row);
        });

        setText("progress-total", `${progress.completed_steps || 0} of ${progress.total_steps || 6} completed · ${progress.percentage || 0}%`);
    }

    function renderDashboard(data) {
        const student = data.student || {};
        const progress = data.assessment_progress || {};
        const holland = data.holland_code || {};
        const profile = data.career_profile || {};
        const name = (student.full_name || "Student").trim();

        setText("student-name", name);
        setText("welcome-name", name);
        setText("student-avatar", name.charAt(0).toUpperCase());
        setText("student-class", student.class ? `Student · Class ${student.class}` : "Student");
        setText("holland-code", holland.code || "—");
        setText("holland-types", holland.label || "Complete your RIASEC assessment to discover your interests.");
        setText("sidebar-code", holland.code || "—");
        setText("sidebar-types", holland.label || "—");
        setText("sidebar-mi", data.top_intelligences && data.top_intelligences.length ? data.top_intelligences[0].name : "—");
        setText("profile-title", holland.code ? `Your ${holland.code} career profile` : "Your career profile");
        setText("profile-description", profile.description || "Complete both assessments to generate your career profile.");

        const miDone = progress.mi && progress.mi.status === "Completed";
        const riasecDone = progress.riasec && progress.riasec.status === "Completed";
        if (miDone && riasecDone) {
            const followUp = data.navigator
                ? "Your navigator will contact you to book the first session."
                : "A navigator will be assigned to help you book the first session.";
            setText("welcome-message", `Both assessments are done and your career profile is ready. ${followUp}`);
        } else if (!miDone) {
            setText("welcome-message", "Complete your MI Assessment to continue building your career profile.");
        } else {
            setText("welcome-message", "Complete your RIASEC Assessment to generate your Holland career profile.");
        }

        const download = document.getElementById("download-profile");
        if (download && profile.pdf_url) {
            download.href = profile.pdf_url;
            download.removeAttribute("aria-disabled");
            download.setAttribute("download", "");
        }

        renderProgress(data);
        renderRankedList("top-intelligences", data.top_intelligences);
        renderRankedList("top-interests", data.top_interests);

        const navigatorName = fullNavigatorName(data.navigator);
        if (navigatorName) {
            const contact = [data.navigator.email, data.navigator.mobile_number].filter(Boolean).join(" · ");
            setText("navigator-details", `${navigatorName}${contact ? ` · ${contact}` : ""}`);
        } else {
            setText("navigator-details", "Your navigator has not been assigned yet.");
        }

        const sessions = data.sessions || [];
        if (sessions.length) {
            const first = sessions[0];
            setText("session-details", `${first.status || "Scheduled"}${first.session_date ? ` · ${formatDate(first.session_date)}` : ""}${first.session_mode ? ` · ${first.session_mode}` : ""}`);
        } else {
            setText("session-details", "Your first counselling session has not been scheduled yet.");
        }

        console.log("Student loaded:", name);
    }

    function showError(error) {
        console.error("Student dashboard API error:", error);
        const content = document.getElementById("dashboard-content");
        if (content) {
            content.innerHTML = '<div class="j-error"><h2>Unable to load dashboard</h2><p>Please refresh the page and try again.</p></div>';
        }
    }

    function loadDashboard() {
        frappe.call({
            method: "jcnp_management.api.get_student_dashboard",
            callback: function (response) {
                if (!response.message || response.message.success === false) {
                    showError("No dashboard data returned");
                    return;
                }
                renderDashboard(response.message);
            },
            error: showError
        });
    }

    document.addEventListener("click", function (event) {
        const disabledDownload = event.target.closest('#download-profile[aria-disabled="true"]');
        if (disabledDownload) {
            event.preventDefault();
            if (window.frappe && frappe.show_alert) frappe.show_alert({ message: "Your PDF report is not available yet.", indicator: "orange" });
        }
    });

    document.addEventListener("click", function (event) {
        if (!event.target.closest("#jcnp-logout")) return;
        frappe.call({ method: "logout", callback: function () { window.location.href = "/jcnp-login"; } });
    });

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", loadDashboard);
    } else {
        loadDashboard();
    }
})();
