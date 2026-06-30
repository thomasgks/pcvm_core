# Copyright (c) 2026, Printechs and contributors

from pcvm_core.setup_pcvm_core import BASELINE_DESK_ROLES, add_custom_docperm


def ensure_wallet_permissions():
	admin = "PCVM Administrator"
	manager = "PCVM Manager"
	finance = "PCVM Finance Manager"
	cashier = "PCVM Cashier"
	auditor = "PCVM Auditor"

	full = dict(read=1, write=1, create=1, delete=1, email=1, export=1, print=1, report=1, share=1)
	read_only = dict(read=1, email=1, export=1, print=1, report=1, share=1)
	manager_ops = dict(read=1, write=1, create=1, email=1, export=1, print=1, report=1, share=1)
	finance_ops = dict(read=1, write=1, create=1, email=1, export=1, print=1, report=1, share=1)
	cashier_hold = dict(read=1, create=1, write=1, email=1, export=1, print=1, report=1, share=1)

	doctype_permissions = {
		"PCVM Wallet Settings": [
			(admin, full),
			(finance, finance_ops),
			(manager, read_only),
			(auditor, read_only),
		],
		"PCVM Wallet Account": [
			(admin, full),
			(manager, manager_ops),
			(finance, read_only),
			(cashier, read_only),
			(auditor, read_only),
		],
		"PCVM Wallet Transaction": [
			(admin, full),
			(manager, manager_ops),
			(finance, read_only),
			(cashier, read_only),
			(auditor, read_only),
		],
		"PCVM Wallet Hold": [
			(admin, full),
			(manager, manager_ops),
			(cashier, cashier_hold),
			(finance, read_only),
			(auditor, read_only),
		],
		"PCVM Wallet Adjustment": [
			(admin, full),
			(manager, manager_ops),
			(finance, finance_ops),
			(auditor, read_only),
		],
	}

	for doctype, role_perms in doctype_permissions.items():
		for role, perms in role_perms:
			add_custom_docperm(doctype, role, 0, **perms)
		for role in BASELINE_DESK_ROLES:
			add_custom_docperm(doctype, role, 0, **full)


def ensure_wallet_settings():
	import frappe

	if not frappe.db.exists("PCVM Wallet Settings", "PCVM Wallet Settings"):
		doc = frappe.new_doc("PCVM Wallet Settings")
		doc.insert(ignore_permissions=True)
		return

	doc = frappe.get_single("PCVM Wallet Settings")
	updated = False
	if not doc.wallet_gl_posting_mode:
		doc.wallet_gl_posting_mode = "End of Day Batch"
		updated = True
	if doc.skip_wallet_gl is None:
		doc.skip_wallet_gl = 0
		updated = True
	if updated:
		doc.save(ignore_permissions=True)


def ensure_wallet_custom_fields():
	import frappe

	custom_fields = [
		{
			"dt": "POS Sales Posting Entry",
			"fieldname": "wallet_journal_entry",
			"label": "Wallet Journal Entry",
			"fieldtype": "Link",
			"options": "Journal Entry",
			"insert_after": "commission_journal_entry",
			"read_only": 1,
		},
	]

	for field in custom_fields:
		if frappe.db.exists("Custom Field", {"dt": field["dt"], "fieldname": field["fieldname"]}):
			continue
		doc = frappe.get_doc({"doctype": "Custom Field", **field})
		doc.insert(ignore_permissions=True)
