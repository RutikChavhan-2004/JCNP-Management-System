frappe.ready(function () {
    frappe.web_form.validate = function () {
        const studentEmail = String(
            frappe.web_form.get_value("email_id") || ""
        ).trim().toLowerCase();
        const parentEmail = String(
            frappe.web_form.get_value("parent_email_id") || ""
        ).trim().toLowerCase();

        if (studentEmail === parentEmail) {
            frappe.msgprint({
                title: "Different emails required",
                message: "Student and Parent email must be different.",
                indicator: "red"
            });
            return false;
        }

        // Status is intentionally hidden from the public form.
        frappe.web_form.doc.status = "Pending Consent";
        return true;
    };

    frappe.web_form.after_save = function () {
        $(".success-title").text("Registration received");
        $(".success-message").text(
            "A confirmation email has been sent to the student and a consent request has been sent to the parent."
        );
    };
});
