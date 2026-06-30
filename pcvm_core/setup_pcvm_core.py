# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

"""Create PCVM roles and permissions (idempotent)."""

import frappe
from frappe.core.doctype.doctype.doctype import validate_permissions_for_doctype

ROLES = [
	{"role_name": "PCVM Administrator", "desk_access": 1},
	{"role_name": "PCVM Manager", "desk_access": 1},
	{"role_name": "PCVM Finance Manager", "desk_access": 1},
	{"role_name": "PCVM Marketing Manager", "desk_access": 1},
	{"role_name": "PCVM Store Manager", "desk_access": 1},
	{"role_name": "PCVM Cashier", "desk_access": 1},
	{"role_name": "PCVM Auditor", "desk_access": 1},
	{"role_name": "PCVM API User", "desk_access": 0},
]

BASELINE_DESK_ROLES = ("System Manager",)


def add_custom_docperm(doctype: str, role: str, if_owner: int = 0, **perms: int) -> None:
	if frappe.db.get_value(
		"Custom DocPerm",
		{"parent": doctype, "role": role, "permlevel": 0, "if_owner": if_owner},
		"name",
	):
		return
	row = frappe.get_doc(
		{
			"doctype": "Custom DocPerm",
			"parent": doctype,
			"parenttype": "DocType",
			"parentfield": "permissions",
			"role": role,
			"permlevel": 0,
			"if_owner": if_owner,
			**perms,
		}
	)
	row.insert(ignore_permissions=True)
	validate_permissions_for_doctype(doctype)


def ensure_roles():
	for role in ROLES:
		if frappe.db.exists("Role", role["role_name"]):
			continue
		frappe.get_doc({"doctype": "Role", **role}).insert(ignore_permissions=True)


def ensure_permissions():
	admin = "PCVM Administrator"
	manager = "PCVM Manager"
	finance = "PCVM Finance Manager"
	marketing = "PCVM Marketing Manager"
	store = "PCVM Store Manager"
	cashier = "PCVM Cashier"
	auditor = "PCVM Auditor"
	api_user = "PCVM API User"

	full = dict(read=1, write=1, create=1, delete=1, email=1, export=1, print=1, report=1, share=1)
	read_only = dict(read=1, email=1, export=1, print=1, report=1, share=1)
	operational = dict(read=1, write=1, create=1, email=1, export=1, print=1, report=1, share=1)
	finance_settings = dict(read=1, write=1, email=1, export=1, print=1, report=1, share=1)

	doctype_permissions = {
		"PCVM Settings": [
			(admin, full),
			(manager, read_only),
			(finance, finance_settings),
		],
		"PCVM Profile": [
			(admin, full),
			(manager, operational),
			(cashier, read_only),
			(api_user, {"read": 1, "create": 1}),
		],
		"PCVM Audit Log": [
			(admin, full),
			(finance, read_only),
			(auditor, read_only),
		],
		"PCVM Module License": [
			(admin, full),
			(finance, finance_settings),
		],
		"PCVM API Log": [
			(admin, full),
			(auditor, read_only),
			(api_user, {"read": 1}),
		],
		"PCVM Notification Queue": [
			(admin, full),
			(manager, operational),
		],
		"PCVM Scheduler Log": [
			(admin, full),
			(auditor, read_only),
		],
	}

	for doctype, role_perms in doctype_permissions.items():
		for role, perms in role_perms:
			add_custom_docperm(doctype, role, 0, **perms)
		for role in BASELINE_DESK_ROLES:
			add_custom_docperm(doctype, role, 0, **full)

	# Future module placeholders — read access for marketing and store managers
	for doctype in ("PCVM Profile", "PCVM Settings"):
		add_custom_docperm(doctype, marketing, 0, **read_only)
		add_custom_docperm(doctype, store, 0, **read_only)


def ensure_default_module_licenses():
	"""Create placeholder module license rows for edition configuration."""
	modules = (
		"Wallet",
		"Loyalty",
		"Gift Voucher",
		"Coupon",
		"Membership",
		"Campaign",
		"Cashback",
		"Portal",
		"Mobile API",
	)
	settings = frappe.get_single("PCVM Settings")
	for module_name in modules:
		if frappe.db.exists("PCVM Module License", module_name):
			continue
		frappe.get_doc(
			{
				"doctype": "PCVM Module License",
				"module_name": module_name,
				"enabled": 0,
				"edition": settings.module_edition or "Starter",
				"status": "Active",
			}
		).insert(ignore_permissions=True)
