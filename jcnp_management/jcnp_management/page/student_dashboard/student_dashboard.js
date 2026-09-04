frappe.pages["student-dashboard"].on_page_load = function (wrapper) {
    "use strict";

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "Student Dashboard",
        single_column: true,
    });

    page.set_title_sub("JCNP Student Portal");
    frappe.app.sidebar.setup("JCNP Student Portal");
    frappe.app.sidebar.wrapper
        .off("click.jcnpStudentNavigation")
        .on("click.jcnpStudentNavigation", 'a[href^="/desk/student-dashboard#"]', function (event) {
            event.preventDefault();
            if (this.hash === "#logout") {
                frappe.confirm("Are you sure you want to log out?", function () {
                    frappe.call({ method: "logout" }).then(function () {
                        window.location.replace("/jcnp-login");
                    });
                });
                return;
            }
            window.location.assign(this.href);
        });
    frappe.app.sidebar.wrapper.find('a[href^="/desk/student-dashboard#"]').removeAttr("target");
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
