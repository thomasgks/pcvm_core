# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

"""Shared validation helpers."""

import frappe
from frappe import _


def validate_required(value, fieldname: str):
	if value in (None, ""):
		frappe.throw(_("{0} is mandatory").format(fieldname))


def validate_customer_active(customer: str):
	if not customer:
		frappe.throw(_("Customer is mandatory"))

	if not frappe.db.exists("Customer", customer):
		frappe.throw(_("Customer {0} does not exist").format(customer))

	if frappe.db.get_value("Customer", customer, "disabled"):
		frappe.throw(_("Customer {0} is not active").format(customer))


def validate_company(company: str):
	if not company:
		frappe.throw(_("Company is mandatory"))

	if not frappe.db.exists("Company", company):
		frappe.throw(_("Company {0} does not exist").format(company))
