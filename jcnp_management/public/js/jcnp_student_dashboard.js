(function () {
    "use strict";

    let dashboardData = null;

    function setText(id, value) {
        const element = document.getElementById(id);
        if (element) element.textContent = value || "—";
    }

    function formatPercent(value) {
        const number = Number(value);
        return Number.isFinite(number) ? `${Math.round(number)}%` : "—";
    }

    function renderAssessmentNavStatus(id, status) {
        const dot = document.getElementById(id);
        if (!dot) return;
        const normalized = String(status || "Not Started").trim();
        dot.classList.toggle("complete", normalized === "Completed");
        dot.classList.toggle("in-progress", normalized === "In Progress" || normalized === "Started");
        dot.title = normalized;
        dot.setAttribute("aria-label", `${id === "nav-mi-status" ? "MI Assessment" : "RIASEC Assessment"} status: ${normalized}`);
    }

    function formatDate(value) {
        if (!value) return "";
        const date = new Date(String(value).replace(" ", "T"));
        return Number.isNaN(date.getTime())
            ? String(value)
            : date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
    }

    function formatDateTime(value) {
        if (!value) return "—";
        const date = new Date(String(value).replace(" ", "T"));
        return Number.isNaN(date.getTime())
            ? String(value)
            : date.toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
    }

    function localDateTimeValue(offsetHours) {
        const date = new Date(Date.now() + (offsetHours || 0) * 3600000);
        return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    }

    function fullNavigatorName(navigator) {
        if (!navigator) return "";
        return [navigator.navigator_name, navigator.navigator_last_name].filter(Boolean).join(" ").trim();
    }

    const careerStreams = {
        Realistic: {
            title: "Health, sport & physical wellbeing",
            paths: ["Physiotherapy", "Sports science", "Occupational therapy", "Nursing & allied health"]
        },
        Investigative: {
            title: "Research & applied sciences",
            paths: ["Environmental studies", "Life sciences", "Data research", "Engineering"]
        },
        Artistic: {
            title: "Design, media & creative expression",
            paths: ["Visual design", "Media & content", "Writing & publishing", "UX design"]
        },
        Social: {
            title: "People, communication & social impact",
            paths: ["Psychology & counselling", "Teaching", "Media & journalism", "Social work"]
        },
        Enterprising: {
            title: "Business, leadership & enterprise",
            paths: ["Management", "Entrepreneurship", "Sales & marketing", "Event management"]
        },
        Conventional: {
            title: "Finance, systems & organisation",
            paths: ["Accounting & audit", "Banking & compliance", "Business operations", "Process administration"]
        }
    };

    const intelligenceStyles = {
        Linguistic: "clear communication and word-based learning",
        "Logical-Mathematical": "structured and analytical problem-solving",
        Spatial: "visual thinking, diagrams and design",
        "Bodily-Kinesthetic": "movement and hands-on learning",
        Musical: "rhythm, sound and musical patterns",
        Interpersonal: "collaboration and understanding people",
        Intrapersonal: "self-reflection and independent goal-setting",
        Naturalistic: "patterns in nature and outdoor environments"
    };

    function scoreOutOfFour(item) {
        const score = Number(item && item.score);
        const value = Number.isFinite(score) ? score : Number(item && item.percentage) / 25;
        return Number.isFinite(value) ? value.toFixed(2).replace(/0$/, "").replace(/\.0$/, "") : "—";
    }

    function renderCareerProfile(data) {
        const student = data.student || {};
        const profile = data.career_profile || {};
        const holland = data.holland_code || {};
        const intelligences = data.intelligences || data.top_intelligences || [];
        const interests = data.interests || data.top_interests || [];
        const firstName = String(student.full_name || "Student").trim().split(/\s+/)[0];
        const navigatorName = fullNavigatorName(data.navigator);
        const generatedOn = formatDate(profile.generated_on);

        let intro = "A short read of what your two assessments say together.";
        if (generatedOn) intro += ` Generated ${generatedOn}`;
        if (navigatorName) intro += " and shared with your navigator.";
        else if (generatedOn) intro += ".";
        setText("career-view-intro", intro);

        if (!profile.ready || !intelligences.length || !interests.length) {
            setText("career-view-summary", "Complete both assessments to generate your career profile.");
            return;
        }

        const topMi = intelligences.slice(0, 3);
        const topRi = interests.slice(0, 3);
        const topMiText = topMi.slice(0, 2).map(function (item) {
            return `${item.name} (${scoreOutOfFour(item)})`;
        }).join(", ");
        const supporting = topMi[2] ? `${topMi[2].name} (${scoreOutOfFour(topMi[2])})` : "—";
        const hollandText = `${holland.code || "—"} · ${topRi.map(function (item) { return item.name; }).join(" → ")}`;
        const naturalStyle = `${intelligenceStyles[topMi[0].name] || topMi[0].name}, comfortable with ${topRi.slice(0, 2).map(function (item) { return item.name.toLowerCase(); }).join(" and ")} activities`;
        const growthItems = intelligences.slice(-2).concat(interests.slice(-1)).map(function (item) { return item.name; });
        const summary = profile.description || `${firstName}'s strongest intelligences are ${topMi.map(function (item) { return item.name; }).join(", ")}. The leading career interests are ${topRi.map(function (item) { return item.name; }).join(", ")}.`;

        setText("career-view-summary", summary);
        setText("career-view-holland", hollandText);
        setText("career-view-mi", topMiText);
        setText("career-view-supporting", supporting);
        setText("career-view-style", naturalStyle.charAt(0).toUpperCase() + naturalStyle.slice(1));
        setText("career-view-growth", `${Array.from(new Set(growthItems)).join(" and ")} currently show lighter preference`);

        const grid = document.getElementById("career-view-streams");
        if (!grid) return;
        grid.replaceChildren();
        interests.slice(0, 4).forEach(function (interest) {
            const stream = careerStreams[interest.name];
            if (!stream) return;
            const card = document.createElement("article");
            card.className = "career-stream-card";
            const title = document.createElement("h4");
            title.textContent = stream.title;
            const reason = document.createElement("p");
            reason.textContent = `${interest.name} is a leading interest (${scoreOutOfFour(interest)}), paired with ${topMi[0].name} (${scoreOutOfFour(topMi[0])}) intelligence.`;
            const tags = document.createElement("div");
            tags.className = "career-tags";
            stream.paths.forEach(function (path) {
                const tag = document.createElement("span");
                tag.className = "career-tag";
                tag.textContent = path;
                tags.appendChild(tag);
            });
            card.append(title, reason, tags);
            grid.appendChild(card);
        });
    }

    const studentViews = new Set(["home", "career-profile", "navigator", "sessions", "account", "help"]);

    function viewFromHash() {
        const view = window.location.hash.replace(/^#/, "");
        return studentViews.has(view) ? view : "home";
    }

    function showStudentView(view) {
        const activeView = studentViews.has(view) ? view : "home";
        document.querySelectorAll("[data-student-page]").forEach(function (page) {
            page.hidden = page.dataset.studentPage !== activeView;
        });
        document.querySelectorAll("[data-student-nav]").forEach(function (link) {
            const isActive = link.dataset.studentNav === activeView;
            link.classList.toggle("active", isActive);
            if (isActive) link.setAttribute("aria-current", "page");
            else link.removeAttribute("aria-current");
        });
        window.scrollTo({ top: 0, behavior: "auto" });
    }

    function renderNavigator(navigator) {
        const empty = document.getElementById("navigator-empty");
        const profile = document.getElementById("navigator-profile");
        const name = fullNavigatorName(navigator);

        if (!navigator || !name) {
            if (empty) empty.hidden = false;
            if (profile) profile.hidden = true;
            return;
        }

        if (empty) empty.hidden = true;
        if (profile) profile.hidden = false;

        const initials = [navigator.navigator_name, navigator.navigator_last_name]
            .filter(Boolean)
            .map(function (part) { return String(part).trim().charAt(0).toUpperCase(); })
            .join("") || "N";
        const assignedOn = navigator.assignment && navigator.assignment.assigned_on;
        const experience = Number(navigator.years_of_experience || 0);
        const status = String(navigator.status || "").trim();

        setText("navigator-name", name);
        setText("navigator-avatar", initials);
        setText("navigator-meta", `Career navigator${assignedOn ? ` · assigned ${formatDate(assignedOn)}` : ""}`);
        setText("navigator-verified", status === "Active" || navigator.active ? "✓ Verified volunteer" : "JCNP navigator");
        setText("navigator-city", navigator.city || "Not specified");
        setText("navigator-languages", navigator.languages || "Not specified");
        setText("navigator-experience", experience ? `${experience} year${experience === 1 ? "" : "s"}` : "Not specified");
        setText("navigator-students", String(Number(navigator.students_guided || 0)));
        setText("navigator-availability", navigator.availability || (navigator.hours_per_month ? `${navigator.hours_per_month} hours per month` : "By appointment"));
        setText("navigator-age-group", navigator.preferred_student_age_group || "JCNP students");
        setText("navigator-qualification", navigator.qualification || "JCNP navigator");
        setText("navigator-specialization", navigator.specialization || "Student career guidance");

        const verifiedOn = formatDate(navigator.verified_on);
        setText("navigator-verification", `JCNP programme coordinator${verifiedOn ? ` · ${verifiedOn}` : ""}`);

        const bioParts = [`${name} is your assigned JCNP career navigator.`];
        if (navigator.specialization) bioParts.push(`Their guidance focus includes ${navigator.specialization}.`);
        if (experience) bioParts.push(`They bring ${experience} year${experience === 1 ? "" : "s"} of experience.`);
        setText("navigator-bio", bioParts.join(" "));
        setText("navigator-intro", `${name} will help you understand what your results mean and decide what to explore next.`);

        const message = document.getElementById("navigator-message");
        if (message) {
            if (navigator.email) {
                message.hidden = false;
                message.href = `mailto:${navigator.email}?subject=${encodeURIComponent("JCNP student portal message")}`;
            } else {
                message.hidden = true;
            }
        }

        const tags = document.getElementById("navigator-tags");
        if (tags) {
            tags.replaceChildren();
            const specialties = String(navigator.specialization || "")
                .split(/[,;\n]+/)
                .map(function (item) { return item.trim(); })
                .filter(Boolean);
            const items = specialties.concat([
                "Understanding assessment results",
                "Subject and stream choices",
                "Career exploration",
                navigator.preferred_student_age_group ? `Guidance for ${navigator.preferred_student_age_group}` : "Planning practical next steps"
            ]);
            Array.from(new Set(items)).slice(0, 8).forEach(function (item) {
                const tag = document.createElement("span");
                tag.className = "navigator-tag";
                tag.textContent = item;
                tags.appendChild(tag);
            });
        }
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

    function renderSessions(sessions, navigator) {
        const list = document.getElementById("session-list");
        if (!list) return;
        list.replaceChildren();

        if (!sessions || !sessions.length) {
            const row = document.createElement("div");
            row.className = "session-row";
            const marker = document.createElement("span");
            marker.textContent = "1";
            const copy = document.createElement("div");
            const title = document.createElement("strong");
            title.textContent = "First counselling session — not booked yet";
            const detail = document.createElement("small");
            const navigatorName = fullNavigatorName(navigator);
            detail.textContent = navigatorName
                ? `${navigatorName} is assigned. A session time can now be agreed.`
                : "A session can be booked after your Navigator is assigned.";
            copy.append(title, detail);
            row.append(marker, copy);
            list.appendChild(row);
            return;
        }

        sessions.forEach(function (session, index) {
            const row = document.createElement("div");
            row.className = "session-row";
            const marker = document.createElement("span");
            marker.textContent = String(index + 1);
            const copy = document.createElement("div");
            const title = document.createElement("strong");
            title.textContent = `Session ${index + 1} · ${session.status || "Scheduled"}`;
            const detail = document.createElement("small");
            const details = [];
            if (session.session_date) details.push(formatDateTime(session.session_date));
            if (session.start_time) details.push(String(session.start_time).slice(0, 5));
            if (session.session_mode) details.push(session.session_mode);
            if (session.follow_up_required) {
                details.push(session.follow_up_date ? `Follow-up ${formatDate(session.follow_up_date)}` : "Follow-up required");
            }
            detail.textContent = details.join(" · ") || "Schedule details will appear here.";
            copy.append(title, detail);
            if (session.status === "Proposed") {
                const actions = document.createElement("div");
                actions.className = "student-session-actions";
                if (session.proposed_by === "Navigator") {
                    const accept = document.createElement("button");
                    accept.type = "button";
                    accept.className = "btn-ui btn-primary-ui";
                    accept.dataset.sessionAction = "accept";
                    accept.dataset.session = session.name;
                    accept.textContent = "Accept";
                    const decline = document.createElement("button");
                    decline.type = "button";
                    decline.className = "btn-ui";
                    decline.dataset.sessionAction = "decline";
                    decline.dataset.session = session.name;
                    decline.textContent = "Decline";
                    actions.append(accept, decline);
                } else {
                    const cancel = document.createElement("button");
                    cancel.type = "button";
                    cancel.className = "btn-ui";
                    cancel.dataset.sessionAction = "cancel";
                    cancel.dataset.session = session.name;
                    cancel.textContent = "Cancel proposal";
                    actions.appendChild(cancel);
                }
                copy.appendChild(actions);
            }
            row.append(marker, copy);
            list.appendChild(row);
        });
    }

    function closeSessionModal() {
        const modal = document.querySelector(".student-modal-backdrop");
        if (modal) modal.remove();
    }

    function showToast(message, isError) {
        document.querySelectorAll(".student-toast").forEach(function (item) { item.remove(); });
        const toast = document.createElement("div");
        toast.className = `student-toast${isError ? " error" : ""}`;
        toast.textContent = message;
        document.body.appendChild(toast);
        window.setTimeout(function () { toast.remove(); }, 4500);
    }

    function openSessionModal() {
        if (!dashboardData || !dashboardData.navigator) {
            showToast("A Navigator must be assigned before you can propose a session.", true);
            return;
        }
        const activeSession = (dashboardData.sessions || []).find(function (session) {
            return ["Proposed", "Confirmed", "Scheduled", "In Progress"].includes(session.status);
        });
        if (activeSession) {
            showToast("Please complete or cancel your active session before proposing another one.", true);
            return;
        }
        closeSessionModal();
        document.body.insertAdjacentHTML("beforeend", `<div class="student-modal-backdrop"><div class="student-modal" role="dialog" aria-modal="true" aria-labelledby="student-session-title"><div class="student-modal-head"><h2 id="student-session-title">Propose a session</h2><button type="button" data-close-student-modal aria-label="Close">×</button></div><form id="student-session-form"><label>Date and time<input name="session_date" type="datetime-local" min="${localDateTimeValue(1)}" value="${localDateTimeValue(24)}" required></label><label>Session mode<select name="session_mode" required><option>Online</option><option>Video Call</option><option>Phone</option><option>Offline</option></select></label><label>Questions or topics<textarea name="student_questions" placeholder="What would you like to discuss?"></textarea></label><div class="student-modal-actions"><button class="btn-ui" type="button" data-close-student-modal>Cancel</button><button class="btn-ui btn-primary-ui" type="submit">Send proposal</button></div></form></div></div>`);
    }

    function portalCall(method, args) {
        return frappe.call({ method: method, args: args || {} }).then(function (response) { return response.message; });
    }

    function showNotifications(notifications) {
        if (!notifications || !notifications.length) return;
        const newest = notifications[0];
        showToast(newest.subject || newest.email_content || "You have a new session notification.");
        portalCall("jcnp_management.api.mark_portal_notifications_read", {
            notifications: notifications.map(function (item) { return item.name; })
        }).catch(function () {});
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
                action.href = "/desk/student-mi-assessment";
                action.textContent = step.complete ? "View results" : "Start";
            } else if (step.key === "riasec") {
                action.href = "/desk/student-riasec-assessment";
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
        renderCareerProfile(data);
        setText("account-student-id", student.name);
        setText("account-student-name", name);
        setText("account-student-class", student.class ? `Class ${student.class}` : "Not specified");
        setText("account-student-school", student.school || "Not specified");
        setText("account-student-city", student.city || "Not specified");
        setText("account-student-email", student.email || "Not specified");
        setText("account-student-phone", student.phone || "Not specified");
        setText("account-student-created", formatDate(student.creation) || "—");
        setText("account-student-status", student.status || "Active");
        setText("account-parent-profile", student.parent_profile || "Not linked");
        setText("account-mi-status", progress.mi && progress.mi.status ? progress.mi.status : "Not Started");
        setText("account-riasec-status", progress.riasec && progress.riasec.status ? progress.riasec.status : "Not Started");
        setText("account-profile-status", profile.status || "Pending");

        const proposeButton = document.getElementById("student-propose-session");
        if (proposeButton) {
            const hasActiveSession = (data.sessions || []).some(function (session) {
                return ["Proposed", "Confirmed", "Scheduled", "In Progress"].includes(session.status);
            });
            // Keep the action clickable so the student gets a useful explanation
            // instead of an apparently broken button. openSessionModal validates it.
            proposeButton.disabled = false;
            proposeButton.title = !data.navigator
                ? "A Navigator must be assigned first"
                : hasActiveSession ? "Complete or cancel the active session first" : "";
        }

        const miStatus = progress.mi && progress.mi.status ? progress.mi.status : "Not Started";
        const riasecStatus = progress.riasec && progress.riasec.status ? progress.riasec.status : "Not Started";
        renderAssessmentNavStatus("nav-mi-status", miStatus);
        renderAssessmentNavStatus("nav-riasec-status", riasecStatus);

        const miDone = miStatus === "Completed";
        const riasecDone = riasecStatus === "Completed";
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

        ["download-profile", "career-view-download"].forEach(function (id) {
            const download = document.getElementById(id);
            if (download && profile.pdf_url) {
                download.href = profile.pdf_url;
                download.removeAttribute("aria-disabled");
                download.setAttribute("download", "");
            }
        });

        renderProgress(data);
        renderRankedList("top-intelligences", data.top_intelligences);
        renderRankedList("top-interests", data.top_interests);

        renderNavigator(data.navigator);
        renderSessions(data.sessions || [], data.navigator);
        showStudentView(viewFromHash());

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
                dashboardData = response.message;
                renderDashboard(dashboardData);
                showNotifications(dashboardData.notifications || []);
            },
            error: showError
        });
    }

    document.addEventListener("click", function (event) {
        const disabledDownload = event.target.closest('#download-profile[aria-disabled="true"], #career-view-download[aria-disabled="true"]');
        if (disabledDownload) {
            event.preventDefault();
            if (window.frappe && frappe.show_alert) frappe.show_alert({ message: "Your PDF report is not available yet.", indicator: "orange" });
        }
    });

    document.addEventListener("click", function (event) {
        if (event.target.closest("#student-propose-session")) openSessionModal();
        if (event.target.closest("[data-close-student-modal]") || event.target.classList.contains("student-modal-backdrop")) closeSessionModal();

        const action = event.target.closest("[data-session-action]");
        if (!action) return;
        action.disabled = true;
        portalCall("jcnp_management.api.respond_student_session", {
            session: action.dataset.session,
            action: action.dataset.sessionAction
        }).then(function () {
            showToast("Session proposal updated.");
            loadDashboard();
        }).catch(function () {
            action.disabled = false;
            showToast("The session could not be updated. Please try again.", true);
        });
    });

    document.addEventListener("submit", function (event) {
        if (event.target.id !== "student-session-form") return;
        event.preventDefault();
        const form = event.target;
        const button = form.querySelector('[type="submit"]');
        const values = Object.fromEntries(new FormData(form).entries());
        button.disabled = true;
        portalCall("jcnp_management.api.propose_student_session", values).then(function () {
            closeSessionModal();
            showToast("Session proposal sent to your Navigator.");
            loadDashboard();
        }).catch(function () {
            button.disabled = false;
            showToast("The session proposal could not be sent. Check the date and try again.", true);
        });
    });

    document.addEventListener("click", function (event) {
        const link = event.target.closest("[data-student-nav], a[href^='#']");
        if (!link || link.getAttribute("aria-disabled") === "true") return;
        const hashView = String(link.getAttribute("href") || "").replace(/^#/, "");
        const view = link.dataset.studentNav || hashView;
        if (!studentViews.has(view)) return;
        event.preventDefault();
        if (window.location.hash !== `#${view}`) window.location.hash = view;
        showStudentView(view);
    }, true);

    window.addEventListener("hashchange", function () {
        showStudentView(viewFromHash());
    });

    document.addEventListener("click", function (event) {
        if (!event.target.closest("#jcnp-logout")) return;
        frappe.call({ method: "logout", callback: function () { window.location.href = "/jcnp-login"; } });
    });

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", function () {
            showStudentView(viewFromHash());
            loadDashboard();
        });
    } else {
        showStudentView(viewFromHash());
        loadDashboard();
    }
})();
