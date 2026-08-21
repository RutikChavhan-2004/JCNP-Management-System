

// ========================================================
// SIDEBAR NAVIGATION
// ========================================================

function setupSidebarNavigation() {

    const routes = {

        home: "student-dashboard",

        mi: "mi-assessment-page",

        riasec: "riasec-assessment"

    };


    const items =
        document.querySelectorAll(
            ".sidebar-item[data-section]"
        );


    items.forEach(function (item) {

        item.addEventListener(
            "click",
            function () {

                const section =
                    item.getAttribute(
                        "data-section"
                    );


                const route =
                    routes[section];


                if (route) {

                    frappe.set_route(
                        route
                    );

                    return;

                }


                // ----------------------------------------
                // Sections not created as separate pages
                // ----------------------------------------

                if (section === "profile") {

                    frappe.msgprint(
                        "Career Profile section is coming soon."
                    );

                    return;

                }


                if (section === "navigator") {

                    frappe.msgprint(
                        "My Navigator section is coming soon."
                    );

                    return;

                }


                if (section === "sessions") {

                    frappe.msgprint(
                        "My Sessions section is coming soon."
                    );

                    return;

                }


                if (section === "account") {

                    frappe.set_route(
                        "Form",
                        "User",
                        frappe.session.user
                    );

                    return;

                }


                if (section === "help") {

                    frappe.msgprint(
                        "JCNP Help section is coming soon."
                    );

                    return;

                }

            }
        );

    });


    // ====================================================
    // LOGOUT
    // ====================================================

    const logout =
        document.getElementById(
            "jcnp-logout"
        );


    if (logout) {

        logout.addEventListener(
            "click",
            function () {

                frappe.call({

                    method: "logout",

                    callback: function () {

                        window.location.href =
                            "/login";

                    }

                });

            }
        );

    }

}


// ============================================================
// INITIALIZE SIDEBAR NAVIGATION
// ============================================================

if (document.readyState === "loading") {

    document.addEventListener(
        "DOMContentLoaded",
        function () {
            setupSidebarNavigation();
        }
    );

} else {

    setupSidebarNavigation();

}
