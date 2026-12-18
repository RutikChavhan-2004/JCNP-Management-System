app_name = "jcnp_management"
app_title = "JCNP Management"
app_publisher = "SMB Digital Way"
app_description = "Student assessment, counselling and career management system for the JCNP programme."
app_email = "rutik7392@gmail.com"
app_license = "mit"

after_migrate = [
    "jcnp_management.api.configure_jcnp_registration_flow",
    "jcnp_management.services.assignment_notifications.ensure_templates",
]

fixtures = [
    {
        "dt": "Email Template",
        "filters": [
            [
                "name",
                "in",
                [
                    "JCNP Parent Consent",
                    "JCNP Portal Login Credentials",
                ],
            ]
        ],
    },
]

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "jcnp_management",
# 		"logo": "/assets/jcnp_management/logo.png",
# 		"title": "JCNP Management",
# 		"route": "/jcnp_management",
# 		"has_permission": "jcnp_management.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/jcnp_management/css/jcnp_management.css"
app_include_js = "/assets/jcnp_management/js/jcnp_student_sidebar.js?v=20260907-3"

# include js, css files in header of web template
# web_include_css = "/assets/jcnp_management/css/jcnp_management.css"
# web_include_js = "/assets/jcnp_management/js/jcnp_management.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "jcnp_management/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"Guardian Consent": "public/js/guardian_consent.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "jcnp_management/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "jcnp_management.utils.jinja_methods",
# 	"filters": "jcnp_management.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "jcnp_management.install.before_install"
# after_install = "jcnp_management.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "jcnp_management.uninstall.before_uninstall"
# after_uninstall = "jcnp_management.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "jcnp_management.utils.before_app_install"
# after_app_install = "jcnp_management.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "jcnp_management.utils.before_app_uninstall"
# after_app_uninstall = "jcnp_management.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "jcnp_management.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

scheduler_events = {
    "all": ["jcnp_management.services.whatsapp.dispatch_pending"],
	"hourly": [
		"jcnp_management.api.send_counselling_session_reminders"
	]
}

# scheduler_events = {
# 	"all": [
# 		"jcnp_management.tasks.all"
# 	],
# 	"daily": [
# 		"jcnp_management.tasks.daily"
# 	],
# 	"hourly": [
# 		"jcnp_management.tasks.hourly"
# 	],
# 	"weekly": [
# 		"jcnp_management.tasks.weekly"
# 	],
# 	"monthly": [
# 		"jcnp_management.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "jcnp_management.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "jcnp_management.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "jcnp_management.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "jcnp_management.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

ignore_links_on_delete = ["JCNP WhatsApp Delivery"]

# Request Events
# ----------------
# before_request = ["jcnp_management.utils.before_request"]
# after_request = ["jcnp_management.utils.after_request"]

# Job Events
# ----------
# before_job = ["jcnp_management.utils.before_job"]
# after_job = ["jcnp_management.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"jcnp_management.auth.validate"
# ]




# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings = []


add_to_apps_screen = [{
    "name": "jcnp_management",
    "title": "JCNP",
    "route": "/app/jcnp"
}]

website_redirects = [
    {
        "source": "/",
        "target": "/jcnp-login",
        "redirect_http_status": 302
    },
    {
        "source": "/portal-login",
        "target": "/jcnp-login",
        "redirect_http_status": 301
    }
]

permission_query_conditions = {
    "Guardian Consent":
        "jcnp_management.api.guardian_consent_permission_query",
    "Student": "jcnp_management.api.student_permission_query",
    "MI Assessment": "jcnp_management.api.mi_assessment_permission_query",
    "RIASEC Assessment": "jcnp_management.api.riasec_assessment_permission_query",
    "Career Report": "jcnp_management.api.career_report_permission_query",
    "Navigation Session": "jcnp_management.api.navigation_session_permission_query",
    "Navigator Assignment": "jcnp_management.api.navigator_assignment_permission_query",
    "Navigator Profile": "jcnp_management.api.navigator_profile_permission_query",
}

has_permission = {
    "Student": "jcnp_management.api.jcnp_record_has_permission",
    "MI Assessment": "jcnp_management.api.jcnp_record_has_permission",
    "RIASEC Assessment": "jcnp_management.api.jcnp_record_has_permission",
    "Career Report": "jcnp_management.api.jcnp_record_has_permission",
    "Navigation Session": "jcnp_management.api.jcnp_record_has_permission",
    "Navigator Assignment": "jcnp_management.api.jcnp_record_has_permission",
    "Navigator Profile": "jcnp_management.api.jcnp_record_has_permission",
}

doc_events = {
    "MI Assessment": {"on_update": [
        "jcnp_management.services.communication_events.assessment_completed",
        "jcnp_management.services.in_app_notifications.assessment_completed",
    ]},
    "RIASEC Assessment": {"on_update": [
        "jcnp_management.services.communication_events.assessment_completed",
        "jcnp_management.services.in_app_notifications.assessment_completed",
    ]},
    "Career Report": {"on_update": [
        "jcnp_management.services.communication_events.report_ready",
        "jcnp_management.services.in_app_notifications.career_report_ready",
    ]},
    "Interest Registration": {
        "before_insert":
            "jcnp_management.api.validate_interest_registration",
        "after_insert":
            "jcnp_management.api.process_interest_registration"
    }
}

on_login = [
    "jcnp_management.api.jcnp_login_redirect"
]


web_include_css = [
    "/assets/jcnp_management/css/jcnp_login.css"
]

website_route_rules = [
    {
        "from_route": "/student-dashboard",
        "to_route": "student_dashboard"
    }
]

before_request = ["jcnp_management.portal_auth.before_request"]
after_request = ["jcnp_management.portal_auth.after_request"]
update_website_context = ["jcnp_management.login_branding.update_website_context"]
override_whitelisted_methods = {
    "frappe.core.doctype.user.user.update_password": "jcnp_management.portal_auth.update_password",
}

# Customize password form return links without changing Frappe authentication.
web_include_js = ["/assets/jcnp_management/js/jcnp_forgot_password.js?v=20260909-2"]

# Make counselling sessions available in the Desk calendar switcher.
calendars = ["Navigation Session"]
