# Copyright (c) 2026, Printechs and contributors

"""Wallet GL posting service."""

import frappe
from frappe.utils import flt, getdate, nowdate

from pcvm_core.pcvm_core.services.audit_service import create_audit_log


def _get_wallet_settings():
	return frappe.get_single("PCVM Wallet Settings")


def _get_receivable_account(company: str) -> str:
	account = frappe.get_cached_value("Company", company, "default_receivable_account")
	if not account:
		frappe.throw(frappe._("Default Receivable Account is not set for Company {0}").format(company))
	return account


def _get_cost_center(company: str) -> str | None:
	return frappe.get_cached_value("Company", company, "cost_center")


def _make_gl_entry(wallet_transaction, gl_map: list[dict]) -> str | None:
	try:
		from erpnext.accounts.general_ledger import make_gl_entries
	except ImportError:
		create_audit_log(
			reference_doctype="PCVM Wallet Transaction",
			reference_name=wallet_transaction.name,
			action="GL Skipped",
			module="Wallet",
			customer=wallet_transaction.customer,
			company=wallet_transaction.company,
			remarks="ERPNext accounts module not available; GL entries skipped",
		)
		return None

	posting_date = wallet_transaction.posting_date or nowdate()
	cost_center = _get_cost_center(wallet_transaction.company)
	entries = []
	for entry in gl_map:
		row = frappe._dict(entry)
		debit = flt(row.get("debit"))
		credit = flt(row.get("credit"))
		if debit and not flt(row.get("debit_in_account_currency")):
			row.debit_in_account_currency = debit
		if credit and not flt(row.get("credit_in_account_currency")):
			row.credit_in_account_currency = credit
		row.update(
			{
				"posting_date": posting_date,
				"company": wallet_transaction.company,
				"voucher_type": "PCVM Wallet Transaction",
				"voucher_no": wallet_transaction.name,
				"remarks": wallet_transaction.remarks,
				"is_advance": "No",
			}
		)
		if not row.get("cost_center"):
			row.cost_center = cost_center
		entries.append(row)

	make_gl_entries(entries, merge_entries=False)
	gl_names = frappe.get_all(
		"GL Entry",
		filters={
			"voucher_type": "PCVM Wallet Transaction",
			"voucher_no": wallet_transaction.name,
		},
		pluck="name",
		limit=1,
	)
	return gl_names[0] if gl_names else None


def post_wallet_credit_gl(wallet_transaction) -> str | None:
	"""Refund to wallet: Debit Receivable, Credit Wallet Liability."""
	settings = _get_wallet_settings()
	if not settings.wallet_liability_account:
		frappe.throw(frappe._("Wallet Liability Account is not configured"))

	amount = flt(wallet_transaction.credit_amount)
	if amount <= 0:
		return None

	receivable = _get_receivable_account(wallet_transaction.company)
	gl_map = [
		{
			"account": receivable,
			"debit": amount,
			"credit": 0,
			"party_type": "Customer",
			"party": wallet_transaction.customer,
			"against": settings.wallet_liability_account,
		},
		{
			"account": settings.wallet_liability_account,
			"debit": 0,
			"credit": amount,
			"against": receivable,
		},
	]
	return _make_gl_entry(wallet_transaction, gl_map)


def post_wallet_debit_gl(wallet_transaction) -> str | None:
	"""Wallet redemption: Debit Wallet Liability, Credit Receivable."""
	settings = _get_wallet_settings()
	if not settings.wallet_liability_account:
		frappe.throw(frappe._("Wallet Liability Account is not configured"))

	amount = flt(wallet_transaction.debit_amount)
	if amount <= 0:
		return None

	receivable = _get_receivable_account(wallet_transaction.company)
	gl_map = [
		{
			"account": settings.wallet_liability_account,
			"debit": amount,
			"credit": 0,
			"against": receivable,
		},
		{
			"account": receivable,
			"debit": 0,
			"credit": amount,
			"party_type": "Customer",
			"party": wallet_transaction.customer,
			"against": settings.wallet_liability_account,
		},
	]
	return _make_gl_entry(wallet_transaction, gl_map)


def post_wallet_expiry_gl(wallet_transaction) -> str | None:
	"""Wallet expiry: Debit Wallet Liability, Credit Receivable (write-off)."""
	return post_wallet_debit_gl(wallet_transaction)
