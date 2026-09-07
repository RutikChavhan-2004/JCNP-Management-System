(function () {
    "use strict";

    const title = "JCNP Student Portal";
    const pages = new Set(["student-dashboard", "student-mi-assessment", "student-riasec-assessment"]);
    const views = new Set(["home", "career-profile", "navigator", "sessions", "account", "help"]);
    const dashboardLinks = 'a[href^="/desk/student-dashboard#"]';
    let pending;

    function syncSidebar() {
        const route = frappe.get_route();
        const sidebar = frappe.app?.sidebar;
        if (route.length !== 1 || !pages.has(route[0]) || !sidebar?.wrapper) return;
        if (!frappe.boot.workspace_sidebar_item?.[title.toLowerCase()]) return;

        if (sidebar.sidebar_title !== title) sidebar.setup(title);

        // URL items are rendered with target=_blank again on every sidebar rebuild.
        sidebar.wrapper.find(dashboardLinks).removeAttr("target");
        sidebar.wrapper.off("click.jcnpStudentNavigation").on(
            "click.jcnpStudentNavigation", dashboardLinks, function (event) {
                if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
                event.preventDefault();
                // Prevent Desk's document click handler from routing this link a second time.
                event.stopPropagation();
                if (this.hash === "#logout") {
                    frappe.confirm("Are you sure you want to log out?", function () {
                        frappe.call({ method: "logout" }).then(function () {
                            window.location.replace("/jcnp-login");
                        });
                    });
                    return;
                }
                window.location.assign(this.href);
            }
        );

        // Frappe compares only pathnames, so every dashboard hash otherwise matches.
        const hash = window.location.hash.slice(1);
        const view = views.has(hash) ? hash : "home";
        sidebar.wrapper.find(".item-anchor[href]").each(function () {
            const url = new URL(this.href, window.location.origin);
            const active = url.pathname === `/desk/${route[0]}` &&
                (route[0] !== "student-dashboard" || url.hash === `#${view}`);
            const item = $(this).parent();
            item.toggleClass("active-sidebar", active);
            if (active) {
                sidebar.active_item = item;
                this.setAttribute("aria-current", "page");
            } else {
                this.removeAttribute("aria-current");
            }
        });
    }

    function scheduleSync() {
        clearTimeout(pending);
        // Page and router handlers can replace the sidebar after on_page_load/show.
        // Run after those handlers, checking the current route again before changing it.
        pending = setTimeout(syncSidebar, 0);
    }

    $(document).on("page-change.jcnpStudentSidebar sidebar_setup.jcnpStudentSidebar", scheduleSync);
    window.addEventListener("hashchange", scheduleSync);
    window.addEventListener("popstate", scheduleSync);
})();
