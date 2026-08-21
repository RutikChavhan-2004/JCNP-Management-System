frappe.pages["jcnp-login"].on_page_load = function (wrapper) {

    frappe.ui.make_app_page({
        parent: wrapper,
        title: "",
        single_column: true
    });

    // =========================================================
    // HIDE DESK UI
    // =========================================================

    $(".layout-side-section").hide();
    $(".desk-sidebar").hide();
    $(".standard-sidebar").hide();
    $(".navbar").hide();
    $(".page-head").hide();

    $(".layout-main-section-wrapper").css({
        width: "100%",
        marginLeft: "0",
        padding: "0"
    });

    $(".layout-main-section").css({
        width: "100%",
        marginLeft: "0",
        padding: "0",
        border: "0"
    });


    // =========================================================
    // HTML
    // =========================================================

    $(wrapper).find(".layout-main-section").html(`

        <div class="jcnp-login-page">

            <div class="jcnp-login-card">

                <div class="jcnp-login-brand">

                    <div class="jcnp-logo">
                        JCNP
                    </div>

                    <div class="jcnp-brand-text">

                        <strong>
                            Jain Career Navigation Programme
                        </strong>

                        <span>
                            Career guidance for students
                        </span>

                    </div>

                </div>


                <div class="jcnp-login-content">

                    <h1>
                        Welcome back
                    </h1>

                    <p class="jcnp-login-subtitle">
                        Sign in to your JCNP student or parent portal
                    </p>


                    <!-- EMAIL -->

                    <div class="jcnp-form-group">

                        <label for="jcnp-email">
                            Email address
                        </label>

                        <input
                            type="email"
                            id="jcnp-email"
                            class="jcnp-input"
                            placeholder="Enter your email address"
                            autocomplete="username"
                        >

                    </div>


                    <!-- PASSWORD -->

                    <div class="jcnp-form-group">

                        <div class="jcnp-password-label">

                            <label for="jcnp-password">
                                Password
                            </label>

                            <a href="/forgot-password">
                                Forgot password?
                            </a>

                        </div>


                        <div class="jcnp-password-wrapper">

                            <input
                                type="password"
                                id="jcnp-password"
                                class="jcnp-input"
                                placeholder="Enter your password"
                                autocomplete="current-password"
                            >

                            <button
                                type="button"
                                id="jcnp-show-password"
                                class="jcnp-password-toggle"
                            >
                                Show
                            </button>

                        </div>

                    </div>


                    <!-- LOGIN -->

                    <button
                        type="button"
                        id="jcnp-login-button"
                        class="jcnp-login-button"
                    >
                        Sign in
                    </button>


                    <div
                        id="jcnp-login-message"
                        class="jcnp-login-message"
                    ></div>


                    <!-- REGISTER -->

                    <div class="jcnp-register">

                        <span>
                            New to JCNP?
                        </span>

                        <a href="/parent-registration">
                            Register as Parent
                        </a>

                    </div>

                </div>


                <div class="jcnp-login-footer">

                    Jain Career Navigation Programme
                    <span>•</span>
                    Student & Parent Portal

                </div>

            </div>

        </div>

    `);


    // =========================================================
    // SHOW / HIDE PASSWORD
    // =========================================================

    $(wrapper).on(
        "click",
        "#jcnp-show-password",
        function () {

            const password =
                $(wrapper).find("#jcnp-password");

            const button = $(this);

            if (password.attr("type") === "password") {

                password.attr("type", "text");

                button.text("Hide");

            } else {

                password.attr("type", "password");

                button.text("Show");

            }

        }
    );


    // =========================================================
    // LOGIN
    // =========================================================

    function jcnp_login() {

        const email =
            $.trim(
                $(wrapper)
                    .find("#jcnp-email")
                    .val()
            );

        const password =
            $(wrapper)
                .find("#jcnp-password")
                .val();

        const button =
            $(wrapper)
                .find("#jcnp-login-button");

        const message =
            $(wrapper)
                .find("#jcnp-login-message");


        message
            .removeClass("success error")
            .text("");


        // -----------------------------------------------------
        // VALIDATION
        // -----------------------------------------------------

        if (!email) {

            message
                .addClass("error")
                .text("Please enter your email address.");

            return;
        }


        if (!password) {

            message
                .addClass("error")
                .text("Please enter your password.");

            return;
        }


        button
            .prop("disabled", true)
            .text("Signing in...");


        // =====================================================
        // FRAPPE LOGIN
        // =====================================================

        frappe.call({

            method: "login",

            args: {
                usr: email,
                pwd: password
            },

            freeze: true,

            freeze_message: "Signing in..."

        }).then(function (response) {

            console.log(
                "JCNP LOGIN RESPONSE:",
                response
            );


            // =================================================
            // IMPORTANT
            // Frappe successful login can return:
            // "Logged In"
            // =================================================

            if (
                response &&
                response.message
            ) {

                message
                    .removeClass("error")
                    .addClass("success")
                    .text(
                        "Login successful. Redirecting..."
                    );


                // Give Frappe a moment to complete
                // session + on_login hook.

                setTimeout(function () {

                    window.location.href =
                        "/";

                }, 500);

                return;
            }


            throw new Error(
                "Login response was empty."
            );

        }).catch(function (error) {

            console.error(
                "JCNP LOGIN ERROR:",
                error
            );


            message
                .removeClass("success")
                .addClass("error")
                .text(
                    "Invalid email or password."
                );


            button
                .prop("disabled", false)
                .text("Sign in");

        });

    }


    // =========================================================
    // LOGIN BUTTON
    // =========================================================

    $(wrapper).on(
        "click",
        "#jcnp-login-button",
        function () {

            jcnp_login();

        }
    );


    // =========================================================
    // ENTER KEY
    // =========================================================

    $(wrapper).on(
        "keydown",
        "#jcnp-email, #jcnp-password",
        function (e) {

            if (e.key === "Enter") {

                e.preventDefault();

                jcnp_login();

            }

        }
    );


    // =========================================================
    // FOCUS EMAIL
    // =========================================================

    setTimeout(function () {

        $(wrapper)
            .find("#jcnp-email")
            .focus();

    }, 300);

};