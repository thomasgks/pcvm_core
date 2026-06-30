# Copyright (c) 2026, Printechs and contributors

"""POS Invoice wallet integration."""

import frappe
from frappe import _
from frappe.utils import cint, flt

from pcvm_core.pcvm_wallet.services.wallet_service import credit_wallet, debit_wallet
from pcvm_core.pcvm_wallet.services.wallet_validation_service import validate_wallet_enabled

WALLET_MODE_KEYWORDS = ("wallet", "e-wallet", "ewallet", "store credit")


def is_wallet_mode_of_payment(mode_of_payment: str | None) -> bool:
	name = (mode_of_payment or "").strip().lower()
	return any(keyword in name for keyword in WALLET_MODE_KEYWORDS)


def ensure_pcvm_profile_for_pos(customer: str, company: str) -> str:
	profile_name = frappe.db.get_value(
		"PCVM Profile",
		{"customer": customer, "company": company},
		"name",
	)
	if profile_name:
		profile = frappe.get_doc("PCVM Profile", profile_name)
		if profile.status != "Active":
			frappe.throw(_("PCVM Profile must be Active for customer {0}").format(customer))
		if not profile.wallet_enabled:
			frappe.db.set_value("PCVM Profile", profile.name, "wallet_enabled", 1)
		return profile.name

	wallet_enabled = 0
	if frappe.db.has_column("Customer", "custom_wallet_enabled"):
		wallet_enabled = cint(frappe.db.get_value("Customer", customer, "custom_wallet_enabled"))
		if not wallet_enabled:
			frappe.db.set_value("Customer", customer, "custom_wallet_enabled", 1, update_modified=False)
			wallet_enabled = 1

	if not wallet_enabled:
		frappe.throw(_("Wallet is not enabled for customer {0}").format(customer))

	settings = frappe.get_single("PCVM Settings")
	profile = frappe.get_doc(
		{
			"doctype": "PCVM Profile",
			"customer": customer,
			"company": company,
			"status": "Active",
			"wallet_enabled": 1,
			"enrollment_source": "POS",
			"preferred_language": settings.default_language or "English",
		}
	)
	frappe.flags.pcvm_audit_action = "Create via POS Wallet"
	profile.insert(ignore_permissions=True)
	frappe.flags.pcvm_audit_action = None
	return profile.name


def process_pos_invoice_wallet(doc, method=None):
	"""Credit/debit wallet when a submitted POS Invoice uses Wallet payment."""
	if doc.doctype != "POS Invoice" or doc.docstatus != 1:
		return
	if frappe.flags.get("pcvm_skip_pos_wallet"):
		return

	try:
		validate_wallet_enabled()
	except Exception as exc:
		frappe.log_error(
			title="PCVM POS wallet skipped",
			message=f"{doc.name}: {exc}",
		)
		return

	if not doc.customer or not doc.company:
		return

	try:
		ensure_pcvm_profile_for_pos(doc.customer, doc.company)
	except Exception as exc:
		frappe.log_error(
			title="PCVM POS wallet profile check failed",
			message=f"{doc.name}: {exc}",
		)
		return

	for payment in doc.payments or []:
		if not is_wallet_mode_of_payment(payment.mode_of_payment):
			continue

		amount = abs(flt(payment.amount))
		if amount <= 0:
			continue

		reference_name = doc.name
		remarks = _("Wallet movement from POS Invoice {0}").format(doc.name)

		try:
			if cint(doc.is_return) or flt(payment.amount) < 0:
				credit_wallet(
					customer=doc.customer,
					company=doc.company,
					amount=amount,
					reference_doctype="POS Invoice",
					reference_name=reference_name,
					transaction_type="Refund Credit",
					remarks=remarks,
					source_channel="POS",
				)
			else:
				debit_wallet(
					customer=doc.customer,
					company=doc.company,
					amount=amount,
					reference_doctype="POS Invoice",
					reference_name=reference_name,
					transaction_type="Purchase Redemption",
					remarks=remarks,
					source_channel="POS",
				)
		except frappe.ValidationError as exc:
			if "Duplicate wallet transaction" in str(exc):
				continue
			frappe.log_error(title="PCVM POS wallet sync failed", message=f"{doc.name}: {exc}")
		except Exception as exc:
			frappe.log_error(title="PCVM POS wallet sync failed", message=f"{doc.name}: {exc}")


def cancel_pos_invoice_wallet(doc, method=None):
	"""Reverse wallet movement when a POS Invoice is cancelled."""
	if doc.doctype != "POS Invoice" or doc.docstatus != 2:
		return

	from pcvm_core.pcvm_wallet.services.wallet_service import reverse_wallet_transaction

	transactions = frappe.get_all(
		"PCVM Wallet Transaction",
		filters={
			"reference_doctype": "POS Invoice",
			"reference_name": doc.name,
			"status": "Posted",
		},
		pluck="name",
	)
	for txn_name in transactions:
		try:
			reverse_wallet_transaction(
				txn_name,
				remarks=f"Reversal for cancelled {doc.name}",
			)
		except Exception as exc:
			frappe.log_error(title="PCVM POS wallet cancel failed", message=f"{doc.name}: {exc}")


def backfill_pos_invoice_wallet(pos_invoice: str):
	"""Manually sync wallet for an already-submitted POS Invoice."""
	doc = frappe.get_doc("POS Invoice", pos_invoice)
	if doc.docstatus != 1:
		frappe.throw(_("POS Invoice must be submitted"))
	process_pos_invoice_wallet(doc)
	return get_pos_invoice_wallet_status(pos_invoice)


def get_pos_invoice_wallet_status(pos_invoice: str) -> dict:
	transactions = frappe.get_all(
		"PCVM Wallet Transaction",
		filters={"reference_doctype": "POS Invoice", "reference_name": pos_invoice},
		fields=["name", "transaction_type", "credit_amount", "debit_amount", "status"],
	)
	balance = None
	customer = frappe.db.get_value("POS Invoice", pos_invoice, "customer")
	company = frappe.db.get_value("POS Invoice", pos_invoice, "company")
	if customer and company:
		summary = get_customer_wallet_summary(customer, company)
		balance = summary.get("wallet_balance")
	return {"pos_invoice": pos_invoice, "transactions": transactions, "current_balance": balance}


def get_customer_wallet_summary(customer: str, company: str | None = None) -> dict:
	"""Return wallet balances for POS/API display without raising."""
	empty = {
		"wallet_account": None,
		"wallet_balance": 0,
		"wallet_available_balance": 0,
		"wallet_currency": None,
	}
	if not customer:
		return empty

	if not company:
		company = frappe.db.get_value("Company", {"name": ["!=", ""]}, "name")

	if not company:
		return empty

	try:
		from pcvm_core.pcvm_wallet.services.wallet_service import get_wallet_account

		account_name = get_wallet_account(customer, company)
		if not account_name:
			return empty

		account = frappe.db.get_value(
			"PCVM Wallet Account",
			account_name,
			["current_balance", "available_balance", "currency"],
			as_dict=True,
		)
		if not account:
			return empty

		return {
			"wallet_account": account_name,
			"wallet_balance": flt(account.current_balance),
			"wallet_available_balance": flt(account.available_balance),
			"wallet_currency": account.currency,
		}
	except Exception:
		return empty
