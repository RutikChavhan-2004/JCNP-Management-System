(function () {
    "use strict";

    const form = document.getElementById("jcnp-login-form");
    const email = document.getElementById("jcnp-email");
    const password = document.getElementById("jcnp-password");
    const submit = document.getElementById("jcnp-login-button");
    const message = document.getElementById("jcnp-login-message");
    const toggle = document.getElementById("jcnp-show-password");
    const dashboardRoutes = new Set([
        "/desk/student-dashboard", "/desk/parent-dashboard",
        "/desk/navigator-dashboard", "/desk/admin-dashboard"
    ]);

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
        return fetch("/api/method/jcnp_management.api.get_jcnp_user_redirect", {
            method: "GET",
            credentials: "same-origin",
            headers: { Accept: "application/json" }
        })
            .then(function (response) {
                if (!response.ok) throw new Error(`Unable to determine portal route (HTTP ${response.status}). Please try again.`);
                return response.json();
            })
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
        const body = new URLSearchParams({ usr: user, pwd: secret });
        fetch("/api/method/login", {
            method: "POST",
            credentials: "same-origin",
            headers: {
                Accept: "application/json",
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"
            },
            body: body.toString()
        })
            .then(function (response) {
                if (!response.ok) throw new Error("Invalid email address or password.");
                return response.json();
            })
            .then(function (response) {
                if (!response.message) throw new Error("Invalid email address or password.");
                loginSucceeded = true;
                showMessage("Login successful. Redirecting...", "success");

                // Frappe also supplies home_page after creating the session.
                // Generic Website/Desk home pages still need the role lookup.
                const route = response.redirect_to && response.redirect_to !== "/jcnp-login"
                    ? response.redirect_to
                    : (dashboardRoutes.has(response.home_page) ? response.home_page : null);
                if (route && route !== "/jcnp-login") {
                    window.location.replace(route);
                    return;
                }

                return redirectForRole();
            })
            .catch(function (error) {
                console.error("JCNP login error:", error);
                const text = loginSucceeded
                    ? `Login successful, but the portal could not redirect. ${error.message || "Please refresh this page."}`
                    : "Invalid email address or password.";
                showMessage(text, "error");
                setSubmitting(false);
            });
    });

    const currentUser = window.frappe && frappe.session && frappe.session.user;
    if (currentUser && currentUser !== "Guest") {
        redirectForRole().catch(function () {
            showMessage("Please sign out of the current account before using the JCNP portal.", "error");
        });
    } else {
        email.focus();
    }
})();
