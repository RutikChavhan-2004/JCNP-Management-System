// Keep Frappe's reset form; return to the JCNP login when leaving it.
(function () {
    "use strict";
    if (window.location.pathname.replace(/\/$/, "") !== "/login") return;

    function updateBackLink() {
        const link = document.querySelector('.for-forgot a[href="#login"]');
        if (link) link.setAttribute("href", "/jcnp-login");
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", updateBackLink, { once: true });
    } else {
        updateBackLink();
    }
})();
