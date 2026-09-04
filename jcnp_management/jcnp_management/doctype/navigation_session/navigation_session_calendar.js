frappe.views.calendar["Navigation Session"] = {
	field_map: {
		start: "session_date",
		end: "session_date",
		id: "name",
		title: "student",
		status: "status",
	},
	style_map: {
		Proposed: "orange",
		Confirmed: "green",
		Scheduled: "blue",
		"In Progress": "yellow",
		Completed: "green",
		Cancelled: "red",
	},
	filters: [
		{
			fieldtype: "Select",
			fieldname: "status",
			label: __("Status"),
			options: "\nProposed\nConfirmed\nScheduled\nIn Progress\nCompleted\nCancelled",
		},
	],
	get_events_method: "frappe.desk.calendar.get_events",
};
