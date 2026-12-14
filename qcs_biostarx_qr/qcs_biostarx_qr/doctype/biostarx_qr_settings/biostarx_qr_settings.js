// Copyright (c) 2026, Quark Cyber Systems FZC and contributors
// For license information, please see license.txt

frappe.ui.form.on("BioStarX QR Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Test Connection"), () => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Please save the settings before testing the connection."));
				return;
			}
			frappe.call({
				method: "qcs_biostarx_qr.qcs_biostarx_qr.doctype.biostarx_qr_settings.biostarx_qr_settings.test_connection",
				freeze: true,
				freeze_message: __("Connecting to BioStar X..."),
				callback: ({ message }) => {
					frappe.msgprint({
						title: __("Test Connection"),
						message: message.message,
						indicator: message.ok ? "green" : "red",
					});
				},
			});
		});
	},
});
