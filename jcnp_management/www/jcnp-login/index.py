import frappe


def get_context(context):
    context.no_cache = 1
    context.show_sidebar = False
    context.show_search = False
    context.no_breadcrumbs = True

    return context
