frappe.views.calendar["Navigation Session"] = {
	field_map: {
		start: "starts_on",
		end: "ends_on",
		id: "name",
		title: "title",
		status: "status",
		allDay: "all_day",
		editable: "can_edit",
	},
	options: { editable: false, selectable: false, droppable: false },
	get_css_class: (event) => ({
		Proposed: "orange",
		Confirmed: "green",
		Scheduled: "blue",
		"In Progress": "yellow",
		Completed: "green",
		Cancelled: "red",
	}[event.status] || "blue"),
	filters: [
		{
			fieldtype: "Select",
			fieldname: "status",
			label: __("Status"),
			options: "\nProposed\nConfirmed\nScheduled\nIn Progress\nCompleted\nCancelled",
		},
	],
	get_events_method: "jcnp_management.services.session_calendar.get_events",
};
