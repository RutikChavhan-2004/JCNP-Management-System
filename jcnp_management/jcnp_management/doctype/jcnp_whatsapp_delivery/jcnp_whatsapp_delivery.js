frappe.ui.form.on("JCNP WhatsApp Delivery", {
    refresh(frm) {
        if (!["System Manager", "JCNP Admin", "JCNP Manager"].some(role => frappe.user.has_role(role))) return;
        if (["Failed", "Skipped"].includes(frm.doc.status)) {
            frm.add_custom_button(__("Retry unsent delivery"), () => {
                frappe.confirm(__("Retry this unsent notification using its original template and current opt-in/settings?"), () => {
                    frappe.call({method: "jcnp_management.services.whatsapp.retry", args: {delivery: frm.doc.name},
                        callback: () => frm.reload_doc()});
                });
            });
        }
    },
});
