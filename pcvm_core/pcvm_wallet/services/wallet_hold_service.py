# Copyright (c) 2026, Printechs and contributors

"""Wallet hold/reservation service."""

import frappe
from frappe import _
from frappe.utils import add_to_date, flt, now_datetime

from pcvm_core.pcvm_core.services.audit_service import create_audit_log
from pcvm_core.pcvm_wallet.services.wallet_service import debit_wallet, get_wallet_account
from pcvm_core.pcvm_wallet.services.wallet_validation_service import (
	validate_active_pcvm_profile,
	validate_sufficient_balance,
	validate_wallet_account_active,
	validate_wallet_enabled,
)


def create_wallet_hold(
	customer: str,
	company: str,
	amount: float,
	reference_doctype: str,
	reference_name: str,
	source_channel: str = "POS",
):
	validate_wallet_enabled()
	validate_active_pcvm_profile(customer, company)
	amount = flt(amount)
	if amount <= 0:
		frappe.throw(_("Hold amount must be greater than zero"))

	account_name = get_wallet_account(customer, company)
	if not account_name:
		frappe.throw(_("Wallet Account not found for Customer {0}").format(customer))

	validate_wallet_account_active(account_name)
	validate_sufficient_balance(account_name, amount)

	settings = frappe.get_single("PCVM Wallet Settings")
	timeout = settings.wallet_reservation_timeout_minutes or 15
	expiry_time = add_to_date(now_datetime(), minutes=timeout)

	hold = frappe.get_doc(
		{
			"doctype": "PCVM Wallet Hold",
			"wallet_account": account_name,
			"customer": customer,
			"company": company,
			"hold_amount": amount,
			"reference_doctype": reference_doctype,
			"reference_name": reference_name,
			"source_channel": source_channel,
			"status": "Active",
			"expiry_time": expiry_time,
		}
	)
	hold.insert(ignore_permissions=True)

	_update_reserved_balance(account_name)
	create_audit_log(
		reference_doctype="PCVM Wallet Hold",
		reference_name=hold.name,
		action="Hold",
		module="Wallet",
		customer=customer,
		company=company,
		new_value={"hold_amount": amount},
		remarks=f"Wallet hold created for {reference_doctype} {reference_name}",
	)
	return hold


def release_wallet_hold(hold_name: str):
	validate_wallet_enabled()
	hold = frappe.get_doc("PCVM Wallet Hold", hold_name)
	if hold.status != "Active":
		frappe.throw(_("Only Active holds can be released"))

	hold.status = "Released"
	hold.save(ignore_permissions=True)
	_update_reserved_balance(hold.wallet_account)

	create_audit_log(
		reference_doctype="PCVM Wallet Hold",
		reference_name=hold.name,
		action="Release",
		module="Wallet",
		customer=hold.customer,
		company=hold.company,
		remarks="Wallet hold released",
	)
	return hold


def consume_wallet_hold(hold_name: str, reference_doctype: str, reference_name: str):
	validate_wallet_enabled()
	hold = frappe.get_doc("PCVM Wallet Hold", hold_name)

	if hold.status == "Expired":
		frappe.throw(_("Expired hold cannot be consumed"))
	if hold.status == "Released":
		frappe.throw(_("Released hold cannot be consumed"))
	if hold.status == "Consumed":
		frappe.throw(_("Hold is already consumed"))
	if hold.status != "Active":
		frappe.throw(_("Hold is not active"))

	if hold.expiry_time and now_datetime() > hold.expiry_time:
		hold.status = "Expired"
		hold.save(ignore_permissions=True)
		_update_reserved_balance(hold.wallet_account)
		frappe.throw(_("Hold has expired"))

	txn = debit_wallet(
		customer=hold.customer,
		company=hold.company,
		amount=flt(hold.hold_amount),
		reference_doctype=reference_doctype,
		reference_name=reference_name,
		transaction_type="Purchase Redemption",
		remarks=f"Consumed hold {hold.name}",
		source_channel=hold.source_channel or "POS",
		skip_balance_check=True,
	)

	hold.status = "Consumed"
	hold.consumed_transaction = txn.name
	hold.save(ignore_permissions=True)
	_update_reserved_balance(hold.wallet_account)

	create_audit_log(
		reference_doctype="PCVM Wallet Hold",
		reference_name=hold.name,
		action="Consume",
		module="Wallet",
		customer=hold.customer,
		company=hold.company,
		new_value={"transaction": txn.name},
		remarks=f"Wallet hold consumed for {reference_doctype} {reference_name}",
	)
	return {"hold": hold.name, "transaction": txn.name}


def expire_wallet_holds():
	from pcvm_core.pcvm_core.services.scheduler_service import (
		log_scheduler_failure,
		log_scheduler_start,
		log_scheduler_success,
	)

	log_name = log_scheduler_start("expire_wallet_holds")
	try:
		expired_holds = frappe.get_all(
			"PCVM Wallet Hold",
			filters={"status": "Active", "expiry_time": ["<", now_datetime()]},
			pluck="name",
		)
		for hold_name in expired_holds:
			hold = frappe.get_doc("PCVM Wallet Hold", hold_name)
			hold.status = "Expired"
			hold.save(ignore_permissions=True)
			_update_reserved_balance(hold.wallet_account)

		log_scheduler_success(log_name, f"Expired {len(expired_holds)} wallet hold(s)")
	except Exception as exc:
		frappe.log_error(title="PCVM expire_wallet_holds failed")
		log_scheduler_failure(log_name, str(exc))


def _update_reserved_balance(wallet_account: str):
	active_holds = frappe.get_all(
		"PCVM Wallet Hold",
		filters={"wallet_account": wallet_account, "status": "Active"},
		fields=["hold_amount"],
	)
	reserved = sum(flt(h.hold_amount) for h in active_holds)
	account = frappe.get_doc("PCVM Wallet Account", wallet_account)
	available = flt(account.current_balance) - reserved
	frappe.db.set_value(
		"PCVM Wallet Account",
		wallet_account,
		{"reserved_balance": reserved, "available_balance": available},
		update_modified=False,
	)
