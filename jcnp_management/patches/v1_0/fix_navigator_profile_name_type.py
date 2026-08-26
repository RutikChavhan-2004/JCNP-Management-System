import frappe


def execute():
    """Allow Navigator naming-series values on sites created with numeric names."""

    if not frappe.db.table_exists("Navigator Profile"):
        return

    column = frappe.db.sql(
        "SHOW COLUMNS FROM `tabNavigator Profile` WHERE Field = 'name'",
        as_dict=True,
    )
    if not column or "char" in str(column[0].get("Type") or "").lower():
        return

    frappe.db.sql(
        "ALTER TABLE `tabNavigator Profile` "
        "MODIFY COLUMN `name` VARCHAR(140) NOT NULL"
    )
