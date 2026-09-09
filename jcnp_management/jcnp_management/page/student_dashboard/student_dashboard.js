frappe.pages["student-dashboard"].on_page_load = function (wrapper) {
    "use strict";

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "Student Dashboard",
        single_column: true,
    });

    page.set_title_sub("JCNP Student Portal");
    frappe.app.sidebar.setup("JCNP Student Portal");
    frappe.require(["/assets/jcnp_management/js/jcnp_student_sidebar.js?v=20260907-3", "/assets/jcnp_management/css/portal_typography.css?v=20260907-3", "/assets/jcnp_management/css/portal_mobile.css?v=20260908-1"], function () {
        frappe.jcnp_sync_portal_sidebar();
    });
    page.main.empty();
    page.main.addClass("jcnp-student-desk-page");

    const root = document.createElement("div");
    root.setAttribute("data-jcnp-student-app", "");
    page.main.get(0).appendChild(root);

    const stylesheetUrl = "/assets/jcnp_management/student_dashboard/assets/student-dashboard.css?v=20260903-1";
    if (!document.querySelector(`link[href="${stylesheetUrl}"]`)) {
        const stylesheet = document.createElement("link");
        stylesheet.rel = "stylesheet";
        stylesheet.href = stylesheetUrl;
        document.head.appendChild(stylesheet);
    }

    const moduleScript = document.createElement("script");
    moduleScript.type = "module";
    moduleScript.src = "/assets/jcnp_management/student_dashboard/assets/student-dashboard.js?v=20260903-1&page=dashboard";
    moduleScript.onerror = function () {
        root.innerHTML = '<div class="frappe-card p-5 text-muted">Unable to load the student dashboard. Please refresh and try again.</div>';
    };
    document.head.appendChild(moduleScript);
};
