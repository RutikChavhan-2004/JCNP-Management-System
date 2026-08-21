frappe.pages['parent-consent'].on_page_load = function(wrapper) {

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: 'Guardian Consent',
        single_column: true
    });

    const params = new URLSearchParams(window.location.search);
    const token = params.get("token");

    const container = $(wrapper).find(".layout-main-section");

    // =========================================================
    // Token Validation
    // =========================================================

    if (!token) {

        container.html(`
            <div class="alert alert-danger">
                Invalid consent link. Token is missing.
            </div>
        `);

        return;
    }

    // =========================================================
    // Loading
    // =========================================================

    container.html(`
        <div class="guardian-consent-container">
            <div class="text-muted">
                Loading consent details...
            </div>
        </div>
    `);

    // =========================================================
    // Get Guardian Consent
    // =========================================================

    frappe.call({

        method: "jcnp_management.api.get_guardian_consent",

        args: {
            token: token
        },

        callback: function(r) {

            if (!r.message || !r.message.success) {

                container.html(`
                    <div class="alert alert-danger">
                        Unable to load consent details.
                    </div>
                `);

                return;
            }

            const data = r.message;

            // =================================================
            // Already Processed
            // =================================================

            if (data.status !== "Pending") {

                container.html(`
                    <div class="guardian-consent-container">

                        <h2>Guardian Consent</h2>

                        <div class="alert alert-warning">
                            This consent request has already been processed.
                        </div>

                        <p>
                            Consent Status:
                            <strong>${frappe.utils.escape_html(data.status || "")}</strong>
                        </p>

                    </div>
                `);

                return;
            }

            // =================================================
            // Consent Form
            // =================================================

            container.html(`

                <div class="guardian-consent-container">

                    <h2>Guardian Consent</h2>

                    <p>
                        Your child
                        <strong>
                            ${frappe.utils.escape_html(data.student_name)}
                        </strong>
                        has expressed interest in the
                        Jain Career Navigation Programme.
                    </p>

                    <div class="form-group">
                        <label>Student</label>

                        <input
                            class="form-control"
                            value="${frappe.utils.escape_html(data.student_name)}"
                            readonly
                        >
                    </div>

                    <div class="form-group">
                        <label>Parent / Guardian</label>

                        <input
                            class="form-control"
                            value="${frappe.utils.escape_html(data.parent_name)}"
                            readonly
                        >
                    </div>

                    <div class="form-group">
                        <label>Email</label>

                        <input
                            class="form-control"
                            value="${frappe.utils.escape_html(data.parent_email)}"
                            readonly
                        >
                    </div>

                    <hr>

                    <h4>Consent</h4>

                    <div class="checkbox">
                        <label>
                            <input
                                type="checkbox"
                                id="assessment-consent"
                            >

                            I consent to my child participating
                            in the JCNP assessments.
                        </label>
                    </div>

                    <div class="checkbox">
                        <label>
                            <input
                                type="checkbox"
                                id="report-consent"
                            >

                            I consent to the generation of my
                            child's career profile report.
                        </label>
                    </div>

                    <div class="checkbox">
                        <label>
                            <input
                                type="checkbox"
                                id="navigator-consent"
                            >

                            I consent to the report being shared
                            with the assigned Navigator.
                        </label>
                    </div>

                    <div class="checkbox">
                        <label>
                            <input
                                type="checkbox"
                                id="statistics-consent"
                            >

                            I consent to anonymised programme
                            statistics being used.
                        </label>
                    </div>

                    <br>

                    <button
                        class="btn btn-primary"
                        id="give-consent"
                    >
                        Give Consent
                    </button>

                    <button
                        class="btn btn-default"
                        id="decline-consent"
                    >
                        Decline
                    </button>

                    <div
                        id="consent-message"
                        style="margin-top: 15px;"
                    ></div>

                </div>
            `);

            // =================================================
            // Give Consent
            // =================================================

            $("#give-consent").on("click", function() {

                // ---------------------------------------------
                // Check all consent options
                // ---------------------------------------------

                if (
                    !$("#assessment-consent").is(":checked") ||
                    !$("#report-consent").is(":checked") ||
                    !$("#navigator-consent").is(":checked") ||
                    !$("#statistics-consent").is(":checked")
                ) {

                    frappe.msgprint(
                        "Please confirm all consent options before continuing."
                    );

                    return;
                }

                const give_button = $("#give-consent");
                const decline_button = $("#decline-consent");

                // ---------------------------------------------
                // Disable buttons
                // ---------------------------------------------

                give_button.prop("disabled", true);
                decline_button.prop("disabled", true);

                give_button.text("Processing...");

                // ---------------------------------------------
                // API Call
                // ---------------------------------------------

                frappe.call({

                    method:
                        "jcnp_management.api.give_guardian_consent",

                    args: {
                        token: token
                    },

                    callback: function(r) {

                        if (
                            r.message &&
                            r.message.success
                        ) {

                            container.html(`

                                <div class="guardian-consent-container">

                                    <div class="alert alert-success">

                                        <h4>
                                            Consent Submitted Successfully
                                        </h4>

                                        <p>
                                            ${frappe.utils.escape_html(
                                                r.message.message
                                            )}
                                        </p>

                                    </div>

                                </div>
                            `);

                        } else {

                            give_button.prop("disabled", false);
                            decline_button.prop("disabled", false);

                            give_button.text("Give Consent");

                            $("#consent-message").html(`

                                <div class="alert alert-danger">
                                    Unable to submit consent.
                                </div>

                            `);
                        }
                    },

                    error: function() {

                        give_button.prop("disabled", false);
                        decline_button.prop("disabled", false);

                        give_button.text("Give Consent");

                        $("#consent-message").html(`

                            <div class="alert alert-danger">
                                An error occurred while submitting
                                your consent. Please try again.
                            </div>

                        `);
                    }

                });

            });


            // =================================================
            // Decline Consent
            // =================================================

            $("#decline-consent").on("click", function() {

                frappe.confirm(
                    "Are you sure you want to decline this consent request?",

                    function() {

                        const give_button = $("#give-consent");
                        const decline_button = $("#decline-consent");

                        give_button.prop("disabled", true);
                        decline_button.prop("disabled", true);

                        decline_button.text("Processing...");

                        // -----------------------------------------
                        // Decline API
                        // -----------------------------------------

                        frappe.call({

                            method:
                                "jcnp_management.api.decline_guardian_consent",

                            args: {
                                token: token
                            },

                            callback: function(r) {

                                if (
                                    r.message &&
                                    r.message.success
                                ) {

                                    container.html(`

                                        <div class="guardian-consent-container">

                                            <div class="alert alert-warning">

                                                <h4>
                                                    Consent Declined
                                                </h4>

                                                <p>
                                                    ${frappe.utils.escape_html(
                                                        r.message.message
                                                    )}
                                                </p>

                                            </div>

                                        </div>

                                    `);

                                } else {

                                    give_button.prop("disabled", false);
                                    decline_button.prop("disabled", false);

                                    decline_button.text("Decline");

                                    $("#consent-message").html(`

                                        <div class="alert alert-danger">
                                            Unable to decline consent.
                                        </div>

                                    `);
                                }

                            },

                            error: function() {

                                give_button.prop("disabled", false);
                                decline_button.prop("disabled", false);

                                decline_button.text("Decline");

                                $("#consent-message").html(`

                                    <div class="alert alert-danger">
                                        An error occurred while declining
                                        consent. Please try again.
                                    </div>

                                `);
                            }

                        });

                    }
                );

            });

        },

        error: function() {

            container.html(`

                <div class="alert alert-danger">
                    Unable to load guardian consent details.
                </div>

            `);

        }

    });

};
