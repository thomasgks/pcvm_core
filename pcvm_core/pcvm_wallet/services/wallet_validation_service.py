# Copyright (c) 2026, Printechs and contributors

"""Wallet validation service."""

import frappe
from frappe import _
from frappe.utils import flt

from pcvm_core.pcvm_core.services.module_service import validate_module_access


def validate_wallet_enabled():
	validate_module_access("Wallet")
	settings = frappe.get_single("PCVM Wallet Settings")
	if not settings.enable_wallet:
		frappe.throw(_("Wallet module is not enabled"))


def validate_active_pcvm_profile(customer: str, company: str):
	profile = frappe.db.get_value(
		"PCVM Profile",
		{"customer": customer, "company": company},
		["name", "status", "wallet_enabled"],
		as_dict=True,
	)
	if not profile:
		frappe.throw(_("Customer must have an active PCVM Profile"))
	if profile.status != "Active":
		frappe.throw(_("PCVM Profile must be Active"))
	if not profile.wallet_enabled:
		frappe.throw(_("Wallet is not enabled on the customer's PCVM Profile"))
	return profile.name


def validate_wallet_account_active(wallet_account: str):
	account = frappe.db.get_value(
		"PCVM Wallet Account",
		wallet_account,
		["name", "status", "customer", "company"],
		as_dict=True,
	)
	if not account:
		frappe.throw(_("Wallet Account {0} does not exist").format(wallet_account))
	if account.status != "Active":
		frappe.throw(_("Wallet Account {0} is not active").format(wallet_account))
	validate_active_pcvm_profile(account.customer, account.company)
	return account


def validate_sufficient_balance(wallet_account: str, amount: float):
	account = frappe.get_doc("PCVM Wallet Account", wallet_account)
	available = flt(account.current_balance) - flt(account.reserved_balance)
	if flt(amount) > available:
		frappe.throw(_("Insufficient wallet balance. Available: {0}").format(available))


def validate_duplicate_reference(
	reference_doctype: str, reference_name: str, transaction_type: str, exclude_name: str | None = None
):
	if not reference_doctype or not reference_name:
		return

	filters = {
		"reference_doctype": reference_doctype,
		"reference_name": reference_name,
		"transaction_type": transaction_type,
		"status": ["in", ["Draft", "Posted"]],
	}
	if exclude_name:
		filters["name"] = ["!=", exclude_name]

	if frappe.db.exists("PCVM Wallet Transaction", filters):
		frappe.throw(
			_("Duplicate wallet transaction for {0} {1} ({2})").format(
				reference_doctype, reference_name, transaction_type
			)
		)
