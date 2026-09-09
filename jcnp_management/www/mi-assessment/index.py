from jcnp_management.portal_auth import website_context


def get_context(context):
    return website_context(context, "JCNP Student")
