frappe.pages["admin-dashboard"].on_page_load = function (wrapper) {
    "use strict";

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "Admin Dashboard",
        single_column: true,
    });

    page.set_title_sub("JCNP Admin Portal");
    frappe.app.sidebar.setup("JCNP Admin Portal");
    frappe.app.sidebar.wrapper
        .off("click.jcnpAdminNavigation")
        .on("click.jcnpAdminNavigation", 'a[href^="/desk/admin-dashboard#"]', function (event) {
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
    frappe.app.sidebar.wrapper.find('a[href^="/desk/admin-dashboard#"]').removeAttr("target");

    const sidebarLabels = {
        home: "Dashboard",
        students: "Student Register",
        parents: "Parent Profiles",
        navigators: "Navigators",
        assessments: "Assessments",
        reports: "Career Reports",
        assignments: "Assignments",
        sessions: "Counselling Sessions",
        consent: "Consent Register",
        analytics: "Reports & Analytics",
        settings: "Settings",
    };
    const updateSidebarActive = function () {
        document.querySelectorAll(".body-sidebar .standard-sidebar-item.active-sidebar")
            .forEach((item) => item.classList.remove("active-sidebar"));
        const label = sidebarLabels[window.location.hash.slice(1)] || sidebarLabels.home;
        const activeItem = [...document.querySelectorAll(".body-sidebar .sidebar-item-container")]
            .find((item) => item.getAttribute("item-name") === label)
            ?.querySelector(":scope > .standard-sidebar-item");
        activeItem?.classList.add("active-sidebar");
    };
    $(window)
        .off("hashchange.jcnpAdminSidebar")
        .on("hashchange.jcnpAdminSidebar", updateSidebarActive);
    requestAnimationFrame(updateSidebarActive);
    setTimeout(updateSidebarActive, 150);

    page.main.empty().addClass("jcnp-admin-desk-page");
    page.main.html(`
        <div id="admin-portal" class="jcnp-admin-desk">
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
    runtime.src = "/admin-dashboard/index.js?v=20260903-2";
    runtime.onerror = function () {
        page.main.find("#a-content").html('<div class="a-error"><strong>Unable to load admin dashboard.</strong><p>Please refresh the page and try again.</p></div>');
    };
    document.head.appendChild(runtime);
};
