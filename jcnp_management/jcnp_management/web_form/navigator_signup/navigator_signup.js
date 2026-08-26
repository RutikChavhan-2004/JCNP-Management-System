frappe.ready(function () {
    frappe.web_form.validate = function () {
        const email = String(frappe.web_form.get_value("email") || "").trim().toLowerCase();

        if (!/^\S+@\S+\.\S+$/.test(email)) {
            frappe.msgprint({
                title: "Valid email required",
                message: "Please enter a valid email address that is not already used by another JCNP account.",
                indicator: "red"
            });
            return false;
        }
        return true;
    };

    frappe.web_form.after_save = function () {
        $(".success-title").text("Navigator account created");
        $(".success-message").text(
            "Your login credentials have been emailed. Use the JCNP Login portal to open your Navigator Dashboard."
        );
        if (!$(".navigator-login-link").length) {
            $(".success-message").after(
                '<p><a class="btn btn-primary navigator-login-link" href="/jcnp-login">Go to JCNP Login</a></p>'
            );
        }
    };
});
