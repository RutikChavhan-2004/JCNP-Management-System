(function () {
    "use strict";

    const form = document.getElementById("jcnp-login-form");
    const email = document.getElementById("jcnp-email");
    const password = document.getElementById("jcnp-password");
    const submit = document.getElementById("jcnp-login-button");
    const message = document.getElementById("jcnp-login-message");
    const toggle = document.getElementById("jcnp-show-password");

    if (!form || !email || !password || !submit || !message) return;

    function showMessage(text, type) {
        message.textContent = text || "";
        message.className = `jcnp-login-message ${type || ""}`;
    }

    function setSubmitting(active) {
        submit.disabled = active;
        submit.textContent = active ? "Signing in..." : "Sign in";
    }

    function redirectForRole() {
        return frappe.call({ method: "jcnp_management.api.get_jcnp_user_redirect" })
            .then(function (response) {
                const route = response.message && response.message.route;
                if (!route || route === "/jcnp-login") {
                    throw new Error("This account is not configured as a JCNP Student, Parent, Navigator, or Admin.");
                }
                window.location.replace(route);
            });
    }

    toggle?.addEventListener("click", function () {
        const showing = password.type === "text";
        password.type = showing ? "password" : "text";
        toggle.textContent = showing ? "Show" : "Hide";
    });

    form.addEventListener("submit", function (event) {
        event.preventDefault();
        const user = email.value.trim();
        const secret = password.value;

        if (!user) {
            showMessage("Please enter your email address.", "error");
            email.focus();
            return;
        }
        if (!secret) {
            showMessage("Please enter your password.", "error");
            password.focus();
            return;
        }

        setSubmitting(true);
        showMessage("", "");
        let loginSucceeded = false;
        frappe.call({ method: "login", args: { usr: user, pwd: secret } })
            .then(function (response) {
                if (!response.message) throw new Error("Invalid email address or password.");
                loginSucceeded = true;
                showMessage("Login successful. Redirecting...", "success");

                const route = response.redirect_to;
                if (route && route !== "/jcnp-login") {
                    window.location.replace(route);
                    return;
                }

                return redirectForRole();
            })
            .catch(function (error) {
                console.error("JCNP login error:", error);
                const text = loginSucceeded
                    ? "Login successful, but the portal could not redirect. Please refresh this page."
                    : "Invalid email address or password.";
                showMessage(text, "error");
                setSubmitting(false);
            });
    });

    if (window.frappe && frappe.session && frappe.session.user !== "Guest") {
        redirectForRole().catch(function () {
            showMessage("Please sign out of the current account before using the JCNP portal.", "error");
        });
    } else {
        email.focus();
    }
})();
