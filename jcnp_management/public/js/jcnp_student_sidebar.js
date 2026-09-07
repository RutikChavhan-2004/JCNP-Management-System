(function () {
    "use strict";

    if (frappe.jcnp_sync_portal_sidebar) {
        frappe.jcnp_sync_portal_sidebar();
        return;
    }

    // Shared Desk navigation for all JCNP portals (asset name retained for existing installs).
    const portals = {
        "student-dashboard": "JCNP Student Portal",
        "student-mi-assessment": "JCNP Student Portal",
        "student-riasec-assessment": "JCNP Student Portal",
        "admin-dashboard": "JCNP Admin Portal",
        "parent-dashboard": "JCNP Parent Portal",
        "navigator-dashboard": "JCNP Navigator Portal",
    };
    const recordViews = {
        "Student": "students", "Parent Profile": "parents", "Navigator Profile": "navigators",
        "MI Assessment": "assessments", "RIASEC Assessment": "assessments",
        "Career Report": "reports", "JCNP Assignment": "assignments",
        "JCNP Assignment Submission": "assignments", "Navigation Session": "sessions",
        "Guardian Consent": "consent", "JCNP Settings": "settings",
        "User": null, "User Permission": null,
    };
    const contextKey = "jcnp.portal.sidebar";
    let portalContext;
    try { portalContext = window.sessionStorage?.getItem(contextKey); } catch (error) { /* storage disabled */ }

    function recordType(route) {
        return ["Form", "List", "Tree"].includes(route[0]) ? route[1] : null;
    }

    function currentPortal() {
        const route = frappe.get_route();
        if (route.length === 1 && portals[route[0]]) return portals[route[0]];
        const type = recordType(route);
        const related = Object.prototype.hasOwnProperty.call(recordViews, type) ||
            (route.length === 1 && route[0] === "permission-manager");
        return related && Object.values(portals).includes(portalContext) ? portalContext : null;
    }

    function configureLoginRedirect() {
        const app = frappe.app;
        if (!app || app.__jcnpLoginRedirect || typeof app.redirect_to_login !== "function") return;
        const original = app.redirect_to_login;
        app.redirect_to_login = function (...args) {
            if (currentPortal()) {
                window.location.replace("/jcnp-login");
                return;
            }
            return original.apply(this, args);
        };
        app.__jcnpLoginRedirect = true;
    }

    let pending;

    function syncSidebar() {
        configureLoginRedirect();
        const route = frappe.get_route();
        const title = currentPortal();
        portalContext = title || null;
        try {
            if (title) window.sessionStorage?.setItem(contextKey, title);
            else window.sessionStorage?.removeItem(contextKey);
        } catch (error) { /* storage disabled */ }
        const sidebar = frappe.app?.sidebar;
        if (!title || !sidebar?.wrapper) return;
        if (!frappe.boot.workspace_sidebar_item?.[title.toLowerCase()]) return;

        const data = frappe.boot.workspace_sidebar_item[title.toLowerCase()];
        const dashboard = Object.keys(portals).find(page => portals[page] === title && page.endsWith("-dashboard"));
        const dashboardLinks = `a[href^="/desk/${dashboard}#"]`;
        const views = new Set(data.items.filter(item => item.url && item.url.includes("#") && !item.url.endsWith("#logout"))
            .map(item => item.url.split("#")[1]));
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
                        frappe.app.logout();
                    });
                    return;
                }
                window.location.assign(this.href);
            }
        );

        // Frappe compares only pathnames, so every dashboard hash otherwise matches.
        const hash = window.location.hash.slice(1);
        let view = views.has(hash) ? hash : "home";
        const type = recordType(route);
        const section = recordViews[type];
        if (route[0] !== dashboard) view = "";
        if (type) {
            view = section || "";
            if (title === "JCNP Parent Portal") {
                view = ({ Student: "children", "Parent Profile": "profile", "Navigator Profile": "navigator" })[type] || view;
            } else if (title === "JCNP Navigator Portal" && type === "Navigator Profile") {
                view = "profile";
            }
        }
        if (route[0] === "permission-manager") view = "";
        const nativePath = type ? `/desk/${type.toLowerCase().replace(/ /g, "-")}` : `/desk/${route[0]}`;
        sidebar.wrapper.find(".item-anchor[href]").each(function () {
            const url = new URL(this.href, window.location.origin);
            const active = (url.pathname === `/desk/${dashboard}` && url.hash === `#${view}`) ||
                (url.pathname === nativePath && !url.hash);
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

    frappe.jcnp_sync_portal_sidebar = scheduleSync;
    scheduleSync();

    $(document).on("page-change.jcnpStudentSidebar sidebar_setup.jcnpStudentSidebar form-refresh.jcnpStudentSidebar", scheduleSync);
    window.addEventListener("hashchange", scheduleSync);
    window.addEventListener("popstate", scheduleSync);
})();
