frappe.ready(function () {
    const content = document.getElementById("consent-content");
    const token = new URLSearchParams(window.location.search).get("token");

    if (!content) return;

    function state(kind, title, message) {
        content.replaceChildren();
        const box = document.createElement("div");
        box.className = `consent-state ${kind || ""}`;
        const heading = document.createElement("h2");
        heading.textContent = title;
        const copy = document.createElement("p");
        copy.textContent = message;
        box.append(heading, copy);
        content.append(box);
    }

    function detail(label, value) {
        const row = document.createElement("div");
        row.className = "consent-detail";
        const key = document.createElement("span");
        key.textContent = label;
        const data = document.createElement("strong");
        data.textContent = value || "—";
        row.append(key, data);
        return row;
    }

    function option(id, label, required) {
        const wrapper = document.createElement("label");
        wrapper.className = "consent-option";
        const input = document.createElement("input");
        input.type = "checkbox";
        input.id = id;
        input.dataset.required = required ? "1" : "0";
        const text = document.createElement("span");
        text.textContent = label;
        wrapper.append(input, text);
        return wrapper;
    }

    function render_form(data) {
        content.replaceChildren();
        const title = document.createElement("h1");
        title.textContent = "Guardian Consent";
        const intro = document.createElement("p");
        intro.className = "consent-intro";
        intro.textContent = `Please review and approve ${data.student_name || "the student's"} participation in JCNP.`;
        const details = document.createElement("div");
        details.className = "consent-details";
        details.append(
            detail("Student", data.student_name),
            detail("Class", data.student_class),
            detail("Parent / Guardian", data.parent_name),
            detail("Parent email", data.parent_email)
        );
        const options = document.createElement("div");
        options.className = "consent-options";
        options.append(
            option("assessment-consent", "I consent to my child participating in JCNP assessments.", true),
            option("report-consent", "I consent to generation of my child's career profile report.", true),
            option("navigator-consent", "I consent to the report being shared with the assigned Navigator.", true),
            option("statistics-consent", "I consent to anonymised programme statistics being used (optional).", false)
        );
        const actions = document.createElement("div");
        actions.className = "consent-actions";
        const approve = document.createElement("button");
        approve.type = "button";
        approve.className = "consent-btn consent-btn-primary";
        approve.textContent = "Give Consent";
        const decline = document.createElement("button");
        decline.type = "button";
        decline.className = "consent-btn";
        decline.textContent = "Decline";
        actions.append(approve, decline);
        content.append(title, intro, details, options, actions);

        approve.addEventListener("click", function () {
            const required = Array.from(content.querySelectorAll('input[data-required="1"]'));
            if (required.some(function (input) { return !input.checked; })) {
                frappe.msgprint("Please confirm all required consent options before continuing.");
                return;
            }
            approve.disabled = true;
            decline.disabled = true;
            approve.textContent = "Processing…";
            frappe.call({
                method: "jcnp_management.api.submit_guardian_consent",
                args: {
                    token: token,
                    assessment_participation: 1,
                    report_generation: 1,
                    share_report_with_navigator: 1,
                    anonymised_programme_statistics: document.getElementById("statistics-consent").checked ? 1 : 0
                }
            }).then(function (response) {
                if (!response.message || !response.message.success) throw new Error("Consent could not be submitted.");
                state("success", "Consent submitted successfully", response.message.message);
            }).catch(function (error) {
                state("error", "Unable to submit consent", error.message || "Please try again.");
            });
        });

        decline.addEventListener("click", function () {
            frappe.confirm("Are you sure you want to decline this consent request?", function () {
                approve.disabled = true;
                decline.disabled = true;
                frappe.call({ method: "jcnp_management.api.decline_guardian_consent", args: { token: token } })
                    .then(function (response) {
                        if (!response.message || !response.message.success) throw new Error("Consent could not be declined.");
                        state("", "Consent declined", response.message.message);
                    })
                    .catch(function (error) {
                        state("error", "Unable to decline consent", error.message || "Please try again.");
                    });
            });
        });
    }

    if (!token) {
        state("error", "Invalid consent link", "The secure consent token is missing.");
        return;
    }

    frappe.call({ method: "jcnp_management.api.get_guardian_consent", args: { token: token } })
        .then(function (response) {
            if (!response.message || !response.message.success) throw new Error("Consent request could not be loaded.");
            render_form(response.message);
        })
        .catch(function (error) {
            state("error", "Consent link unavailable", error.message || "This link is invalid, expired, or already used.");
        });
});
