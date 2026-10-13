frappe.pages["admin-dashboard"].on_page_load = function (wrapper) {
    "use strict";

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "Admin Dashboard",
        single_column: true,
    });

    page.set_title_sub("JCNP Admin Portal");
    frappe.app.sidebar.setup("JCNP Admin Portal");
    frappe.require(["/assets/jcnp_management/js/jcnp_student_sidebar.js?v=20260907-3", "/assets/jcnp_management/css/portal_typography.css?v=20260907-3", "/assets/jcnp_management/css/portal_mobile.css?v=20260908-1"], function () {
        frappe.jcnp_sync_portal_sidebar();
    });
    page.main.empty().addClass("jcnp-admin-desk-page");
    const canCorrectRiasec = frappe.user.has_role("JCNP Admin") || frappe.user.has_role("System Manager");
    page.main.html(`
        <div id="admin-portal" class="jcnp-admin-desk" data-correction-allowed="${canCorrectRiasec ? 1 : 0}">
            <div class="jcnp-admin-runtime" hidden>
                <button data-view="home"></button>
                <button data-view="students"></button>
                <button data-view="parents"></button>
                <button data-view="navigators"></button>
                <button data-view="assessments"></button>
                <button data-view="reports"></button>
                <button data-view="assignments"></button>
                <button data-view="sessions"></button>
                <button data-view="consent"></button>
                <button data-view="analytics"></button>
                <button data-view="settings"></button>
                <button id="a-logout"></button>
                <span id="a-student-count">0</span>
                <span id="a-waiting-count">0</span>
            </div>
            <div class="a-content" id="a-content" aria-live="polite">
                <div class="a-loading">Loading programme dashboard…</div>
            </div>
        </div>
    `);

    const runtimeId = "jcnp-admin-dashboard-runtime";
    document.getElementById(runtimeId)?.remove();
    const runtime = document.createElement("script");
    runtime.id = runtimeId;
    runtime.src = "/admin-dashboard/index.js?v=20261012-1";
    runtime.onerror = function () {
        page.main.find("#a-content").html('<div class="a-error"><strong>Unable to load admin dashboard.</strong><p>Please refresh the page and try again.</p></div>');
    };
    document.head.appendChild(runtime);
};
