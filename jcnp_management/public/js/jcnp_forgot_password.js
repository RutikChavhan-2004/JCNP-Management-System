// Keep Frappe's reset form; return to the JCNP login when leaving it.
(function () {
    "use strict";
    const path = window.location.pathname.replace(/\/$/, "");
    if (!["/login", "/update-password"].includes(path)) return;

    function updateBackLink() {
        if (path === "/login") {
            const link = document.querySelector('.for-forgot a[href="#login"]');
            if (link) link.setAttribute("href", "/jcnp-login");
            return;
        }

        const links = document.querySelectorAll('a[href="/login"], a[href="/login#login"], a[href="login"], a[href="#login"]');
        links.forEach(link => link.setAttribute("href", "/jcnp-login"));

        // Older Frappe reset forms have no return link. Add one without
        // changing the form submission or password validation handlers.
        if (!links.length && !document.querySelector('a[href="/jcnp-login"]')) {
            const form = document.querySelector("form#reset-password");
            if (!form) return;
            const paragraph = document.createElement("p");
            paragraph.className = "text-center mt-3 mb-0";
            const link = document.createElement("a");
            link.setAttribute("href", "/jcnp-login");
            link.textContent = typeof window.__ === "function" ? window.__("Back to Login") : "Back to Login";
            paragraph.appendChild(link);
            form.appendChild(paragraph);
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", updateBackLink, { once: true });
    } else {
        updateBackLink();
    }
})();
