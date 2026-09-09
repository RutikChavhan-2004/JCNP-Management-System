frappe.pages["navigator-dashboard"].on_page_load = function (wrapper) {
    "use strict";

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "Navigator Dashboard",
        single_column: true,
    });

    page.set_title_sub("JCNP Navigator Portal");
    frappe.app.sidebar.setup("JCNP Navigator Portal");
    frappe.require(["/assets/jcnp_management/js/jcnp_student_sidebar.js?v=20260907-3", "/assets/jcnp_management/css/portal_typography.css?v=20260907-3", "/assets/jcnp_management/css/portal_mobile.css?v=20260908-1"], function () {
        frappe.jcnp_sync_portal_sidebar();
    });
    page.main.empty().addClass("jcnp-navigator-desk-page");
    page.main.html(`
        <div id="navigator-portal" class="jcnp-navigator-desk">
            <div class="jcnp-navigator-runtime" hidden>
                <button data-view="home"></button>
                <button data-view="students"></button>
                <button data-view="upcoming"></button>
                <button data-view="sessions"></button>
                <button data-view="reports"></button>
                <button data-view="profile"></button>
                <button data-view="availability"></button>
                <button data-view="resources"></button>
                <button id="n-logout"></button>
                <span id="n-header-name">Navigator</span>
                <span id="n-avatar">N</span>
                <span id="n-header-role">Navigator</span>
                <span id="n-case-count">0</span>
                <span id="n-session-count">0</span>
            </div>
            <div class="n-content" id="n-content" aria-live="polite">
                <div class="n-loading">Loading your navigator workspace…</div>
            </div>
        </div>
    `);

    const runtimeId = "jcnp-navigator-dashboard-runtime";
    document.getElementById(runtimeId)?.remove();
    const runtime = document.createElement("script");
    runtime.id = runtimeId;
    runtime.src = "/navigator-dashboard/index.js?v=20260903-3";
    runtime.onerror = function () {
        page.main.find("#n-content").html('<div class="n-error"><strong>Unable to load navigator dashboard.</strong><p>Please refresh the page and try again.</p></div>');
    };
    document.head.appendChild(runtime);
};
