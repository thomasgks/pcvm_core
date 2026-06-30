# Copyright (c) 2026, Printechs and contributors

"""Core wallet service."""

import frappe
from frappe import _
from frappe.utils import add_days, flt, now_datetime, nowdate, today

from pcvm_core.pcvm_core.services.audit_service import create_audit_log
from pcvm_core.pcvm_core.utils.validators import validate_company, validate_customer_active
from pcvm_core.pcvm_wallet.services.wallet_accounting_service import (
	post_wallet_credit_gl,
	post_wallet_debit_gl,
	post_wallet_expiry_gl,
)
from pcvm_core.pcvm_wallet.services.wallet_gl_service import should_skip_wallet_gl
from pcvm_core.pcvm_wallet.services.wallet_validation_service import (
	validate_active_pcvm_profile,
	validate_duplicate_reference,
	validate_sufficient_balance,
	validate_wallet_account_active,
	validate_wallet_enabled,
)


def get_wallet_account(customer: str, company: str) -> str | None:
	return frappe.db.get_value(
		"PCVM Wallet Account",
		{"customer": customer, "company": company},
		"name",
	)


def create_wallet_account(customer: str, company: str):
	validate_wallet_enabled()
	validate_customer_active(customer)
	validate_company(company)
	validate_active_pcvm_profile(customer, company)

	existing = get_wallet_account(customer, company)
	if existing:
		frappe.throw(_("Wallet Account already exists for this Customer and Company"))

	settings = frappe.get_single("PCVM Wallet Settings")
	doc = frappe.get_doc(
		{
			"doctype": "PCVM Wallet Account",
			"customer": customer,
			"company": company,
			"status": "Active",
			"activation_date": today(),
			"opening_balance": 0,
			"current_balance": 0,
			"reserved_balance": 0,
		}
	)
	if settings.wallet_expiry_days:
		doc.expiry_date = add_days(today(), settings.wallet_expiry_days)

	frappe.flags.pcvm_audit_action = "Create via API"
	doc.insert(ignore_permissions=True)
	frappe.flags.pcvm_audit_action = None
	return doc


def get_wallet_balance(customer: str, company: str) -> dict:
	validate_wallet_enabled()
	validate_active_pcvm_profile(customer, company)

	account_name = get_wallet_account(customer, company)
	if not account_name:
		frappe.throw(_("Wallet Account not found for Customer {0}").format(customer))

	account = frappe.get_doc("PCVM Wallet Account", account_name)
	return {
		"wallet_account": account.name,
		"wallet_number": account.wallet_number,
		"current_balance": flt(account.current_balance),
		"reserved_balance": flt(account.reserved_balance),
		"available_balance": flt(account.current_balance) - flt(account.reserved_balance),
		"currency": account.currency,
		"status": account.status,
	}


def credit_wallet(
	customer: str,
	company: str,
	amount: float,
	reference_doctype: str,
	reference_name: str,
	transaction_type: str,
	remarks: str | None = None,
	source_channel: str = "API",
	skip_gl: bool | None = None,
):
	validate_wallet_enabled()
	validate_active_pcvm_profile(customer, company)
	amount = flt(amount)
	if amount <= 0:
		frappe.throw(_("Amount must be greater than zero"))

	if skip_gl is None:
		skip_gl = should_skip_wallet_gl(source_channel)

	account_name = get_wallet_account(customer, company)
	if not account_name:
		account_doc = create_wallet_account(customer, company)
		account_name = account_doc.name

	validate_wallet_account_active(account_name)
	validate_duplicate_reference(reference_doctype, reference_name, transaction_type)

	account = frappe.get_doc("PCVM Wallet Account", account_name)
	balance_before = flt(account.current_balance)

	txn = frappe.get_doc(
		{
			"doctype": "PCVM Wallet Transaction",
			"wallet_account": account_name,
			"customer": customer,
			"company": company,
			"transaction_type": transaction_type,
			"posting_date": nowdate(),
			"credit_amount": amount,
			"debit_amount": 0,
			"balance_before": balance_before,
			"balance_after": balance_before + amount,
			"reference_doctype": reference_doctype,
			"reference_name": reference_name,
			"source_channel": source_channel,
			"status": "Posted",
			"remarks": remarks,
		}
	)
	txn.insert(ignore_permissions=True)

	if not skip_gl:
		gl_ref = post_wallet_credit_gl(txn)
		if gl_ref:
			frappe.db.set_value("PCVM Wallet Transaction", txn.name, "gl_entry_reference", gl_ref)

	_update_account_after_transaction(account_name, credit=amount)
	create_audit_log(
		reference_doctype="PCVM Wallet Transaction",
		reference_name=txn.name,
		action="Credit",
		module="Wallet",
		customer=customer,
		company=company,
		new_value={"amount": amount, "balance_after": balance_before + amount},
		remarks=remarks or f"Wallet credited {amount}",
	)
	return txn


def debit_wallet(
	customer: str,
	company: str,
	amount: float,
	reference_doctype: str,
	reference_name: str,
	transaction_type: str,
	remarks: str | None = None,
	source_channel: str = "API",
	skip_balance_check: bool = False,
	skip_gl: bool | None = None,
):
	validate_wallet_enabled()
	validate_active_pcvm_profile(customer, company)
	amount = flt(amount)
	if amount <= 0:
		frappe.throw(_("Amount must be greater than zero"))

	if skip_gl is None:
		skip_gl = should_skip_wallet_gl(source_channel)

	account_name = get_wallet_account(customer, company)
	if not account_name:
		frappe.throw(_("Wallet Account not found for Customer {0}").format(customer))

	validate_wallet_account_active(account_name)
	if not skip_balance_check:
		validate_sufficient_balance(account_name, amount)
	validate_duplicate_reference(reference_doctype, reference_name, transaction_type)

	account = frappe.get_doc("PCVM Wallet Account", account_name)
	balance_before = flt(account.current_balance)

	txn = frappe.get_doc(
		{
			"doctype": "PCVM Wallet Transaction",
			"wallet_account": account_name,
			"customer": customer,
			"company": company,
			"transaction_type": transaction_type,
			"posting_date": nowdate(),
			"credit_amount": 0,
			"debit_amount": amount,
			"balance_before": balance_before,
			"balance_after": balance_before - amount,
			"reference_doctype": reference_doctype,
			"reference_name": reference_name,
			"source_channel": source_channel,
			"status": "Posted",
			"remarks": remarks,
		}
	)
	txn.insert(ignore_permissions=True)

	if not skip_gl:
		gl_post = post_wallet_debit_gl if transaction_type != "Expiry" else post_wallet_expiry_gl
		gl_ref = gl_post(txn)
		if gl_ref:
			frappe.db.set_value("PCVM Wallet Transaction", txn.name, "gl_entry_reference", gl_ref)

	_update_account_after_transaction(account_name, debit=amount)
	create_audit_log(
		reference_doctype="PCVM Wallet Transaction",
		reference_name=txn.name,
		action="Debit",
		module="Wallet",
		customer=customer,
		company=company,
		new_value={"amount": amount, "balance_after": balance_before - amount},
		remarks=remarks or f"Wallet debited {amount}",
	)
	return txn


def reverse_wallet_transaction(wallet_transaction: str, remarks: str | None = None, skip_gl: bool | None = None):
	validate_wallet_enabled()
	txn = frappe.get_doc("PCVM Wallet Transaction", wallet_transaction)
	if txn.status != "Posted":
		frappe.throw(_("Only Posted transactions can be reversed"))

	if skip_gl is None:
		skip_gl = should_skip_wallet_gl(txn.source_channel)

	if flt(txn.credit_amount) > 0:
		return debit_wallet(
			customer=txn.customer,
			company=txn.company,
			amount=flt(txn.credit_amount),
			reference_doctype=txn.reference_doctype,
			reference_name=f"{txn.reference_name}-REV",
			transaction_type="Reversal",
			remarks=remarks or f"Reversal of {txn.name}",
			source_channel=txn.source_channel,
			skip_gl=skip_gl,
		)

	return credit_wallet(
		customer=txn.customer,
		company=txn.company,
		amount=flt(txn.debit_amount),
		reference_doctype=txn.reference_doctype,
		reference_name=f"{txn.reference_name}-REV",
		transaction_type="Reversal",
		remarks=remarks or f"Reversal of {txn.name}",
		source_channel=txn.source_channel,
		skip_gl=skip_gl,
	)


def recalculate_wallet_balance(wallet_account: str):
	account = frappe.get_doc("PCVM Wallet Account", wallet_account)
	transactions = frappe.get_all(
		"PCVM Wallet Transaction",
		filters={"wallet_account": wallet_account, "status": "Posted"},
		fields=["credit_amount", "debit_amount", "posting_date", "modified"],
		order_by="posting_date asc, modified asc",
	)

	total_credit = sum(flt(t.credit_amount) for t in transactions)
	total_debit = sum(flt(t.debit_amount) for t in transactions)
	current_balance = flt(account.opening_balance) + total_credit - total_debit

	active_holds = frappe.get_all(
		"PCVM Wallet Hold",
		filters={"wallet_account": wallet_account, "status": "Active"},
		fields=["hold_amount"],
	)
	reserved_balance = sum(flt(h.hold_amount) for h in active_holds)

	last_txn = frappe.get_all(
		"PCVM Wallet Transaction",
		filters={"wallet_account": wallet_account, "status": "Posted"},
		fields=["modified"],
		order_by="modified desc",
		limit=1,
	)

	frappe.db.set_value(
		"PCVM Wallet Account",
		wallet_account,
		{
			"current_balance": current_balance,
			"total_credit": total_credit,
			"total_debit": total_debit,
			"reserved_balance": reserved_balance,
			"available_balance": current_balance - reserved_balance,
			"last_transaction_date": last_txn[0].modified if last_txn else account.last_transaction_date,
		},
		update_modified=False,
	)
	return current_balance


def _update_account_after_transaction(wallet_account: str, credit: float = 0, debit: float = 0):
	account = frappe.get_doc("PCVM Wallet Account", wallet_account)
	new_balance = flt(account.current_balance) + flt(credit) - flt(debit)
	new_credit = flt(account.total_credit) + flt(credit)
	new_debit = flt(account.total_debit) + flt(debit)
	available = new_balance - flt(account.reserved_balance)

	settings = frappe.get_single("PCVM Wallet Settings")
	if new_balance < 0 and not settings.allow_negative_balance:
		frappe.throw(_("Wallet balance cannot become negative"))

	frappe.db.set_value(
		"PCVM Wallet Account",
		wallet_account,
		{
			"current_balance": new_balance,
			"total_credit": new_credit,
			"total_debit": new_debit,
			"available_balance": available,
			"last_transaction_date": now_datetime(),
		},
		update_modified=True,
	)


def get_wallet_history(customer: str, company: str, limit: int = 50) -> list[dict]:
	validate_wallet_enabled()
	account_name = get_wallet_account(customer, company)
	if not account_name:
		return []

	transactions = frappe.get_all(
		"PCVM Wallet Transaction",
		filters={"wallet_account": account_name},
		fields=[
			"name",
			"transaction_type",
			"credit_amount",
			"debit_amount",
			"balance_after",
			"reference_doctype",
			"reference_name",
			"source_channel",
			"posting_date",
			"status",
			"remarks",
		],
		order_by="posting_date desc, modified desc",
		limit=limit,
	)
	return transactions


def wallet_expiry_check():
	"""Daily job: expire wallet accounts past expiry_date with remaining balance."""
	log_name = None
	from pcvm_core.pcvm_core.services.scheduler_service import (
		log_scheduler_failure,
		log_scheduler_start,
		log_scheduler_success,
	)

	log_name = log_scheduler_start("wallet_expiry_check")
	try:
		expired_accounts = frappe.get_all(
			"PCVM Wallet Account",
			filters={
				"status": "Active",
				"expiry_date": ["<", today()],
				"current_balance": [">", 0],
			},
			fields=["name", "customer", "company", "current_balance"],
		)
		count = 0
		for account in expired_accounts:
			balance = flt(account.current_balance)
			if balance <= 0:
				continue
			debit_wallet(
				customer=account.customer,
				company=account.company,
				amount=balance,
				reference_doctype="PCVM Wallet Account",
				reference_name=account.name,
				transaction_type="Expiry",
				remarks="Wallet balance expired",
				source_channel="ERPNext",
			)
			frappe.db.set_value("PCVM Wallet Account", account.name, "status", "Closed")
			count += 1
		log_scheduler_success(log_name, f"Expired {count} wallet account(s)")
	except Exception as exc:
		frappe.log_error(title="PCVM wallet_expiry_check failed")
		log_scheduler_failure(log_name, str(exc))
