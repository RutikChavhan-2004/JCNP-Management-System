frappe.ui.form.on("JCNP Settings", {
    refresh(frm) {
        if (!["System Manager", "JCNP Admin", "JCNP Manager"].some(role => frappe.user.has_role(role))) return;
        frm.add_custom_button(__("WhatsApp deliveries"), () => frappe.set_route("List", "JCNP WhatsApp Delivery"));
        frm.add_custom_button(__("Check WhatsApp Setup"), () => {
            frappe.call({
                method: "jcnp_management.services.whatsapp.configuration",
                callback: ({message}) => {
                    const escape = frappe.utils.escape_html;
                    const rows = message.templates.map(t => `<li>${escape(t.name)} — ${escape(t.status || "Pending")} (${escape(t.language_code || "")})</li>`).join("");
                    frappe.msgprint({title: __("WhatsApp template availability"), message:
                        `<p>${escape(message.account)}</p>${rows ? `<ul>${rows}</ul>` : `<p>${__("No local templates found. Ask your System Manager to sync approved templates through the existing WhatsApp Templates screen.")}</p>`}<p>${__("Map the exact template document name to each enabled event. Use four body parameters: recipient, student/account name, event details, portal URL. No message is sent by this check.")}</p>`});
                },
            });
        });
    },
});
