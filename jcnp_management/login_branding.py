"""Brand Frappe's native login and password recovery page without replacing its forms."""


def update_website_context(context):
	# The native login controller sets this marker before website context hooks run.
	# /login#forgot uses the same server-rendered page; the fragment stays in the browser.
	if context.get("for_test") == "login.html":
		return {"logo": "/assets/jcnp_management/images/jcnp-logo.svg"}
