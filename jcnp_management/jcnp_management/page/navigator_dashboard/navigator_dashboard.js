frappe.pages["navigator-dashboard"].on_page_load = function (wrapper) {
    "use strict";

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "Navigator Dashboard",
        single_column: true,
    });

    page.set_title_sub("JCNP Navigator Portal");
    frappe.app.sidebar.setup("JCNP Navigator Portal");
    frappe.app.sidebar.wrapper
        .off("click.jcnpNavigatorNavigation")
        .on("click.jcnpNavigatorNavigation", 'a[href^="/desk/navigator-dashboard#"]', function (event) {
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
    frappe.app.sidebar.wrapper.find('a[href^="/desk/navigator-dashboard#"]').removeAttr("target");

    const sidebarLabels = {
        home: "My Work",
        students: "My Students",
        upcoming: "Upcoming Sessions",
        sessions: "Session Log",
        reports: "Student Reports",
        profile: "My Profile",
        availability: "Availability",
        resources: "Programme Resources",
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
        .off("hashchange.jcnpNavigatorSidebar")
        .on("hashchange.jcnpNavigatorSidebar", updateSidebarActive);
    requestAnimationFrame(updateSidebarActive);
    setTimeout(updateSidebarActive, 150);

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
