# Copyright (c) 2026, Printechs and contributors

"""Wallet API endpoints."""

import frappe

from pcvm_core.pcvm_core.services.audit_service import log_api_request
from pcvm_core.pcvm_core.services.permission_service import can_access_api
from pcvm_core.pcvm_core.utils.response import error_response, success_response
from pcvm_core.pcvm_wallet.services.wallet_hold_service import (
	consume_wallet_hold,
	create_wallet_hold,
	release_wallet_hold,
)
from pcvm_core.pcvm_wallet.services.wallet_service import (
	create_wallet_account,
	credit_wallet,
	debit_wallet,
	get_wallet_balance,
	get_wallet_history,
)


def _check_api_access(endpoint, payload, customer=None):
	if not can_access_api():
		response = error_response("Not permitted", error_code="PERMISSION_DENIED", status_code=403)
		log_api_request(endpoint, "POST", payload, response, 403, "Failed", customer=customer)
		return response
	return None


def _handle_api(endpoint, payload, customer, fn):
	denied = _check_api_access(endpoint, payload, customer)
	if denied:
		return denied
	try:
		data = fn()
		response = success_response("Success", data=data)
		log_api_request(endpoint, "POST", payload, response, 200, "Success", customer=customer)
		return response
	except frappe.ValidationError as exc:
		response = error_response(str(exc), error_code="VALIDATION_ERROR")
		log_api_request(
			endpoint, "POST", payload, response, 400, "Failed", customer=customer, error_message=str(exc)
		)
		return response
	except Exception as exc:
		response = error_response(str(exc), error_code="SERVER_ERROR", status_code=500)
		log_api_request(
			endpoint, "POST", payload, response, 500, "Failed", customer=customer, error_message=str(exc)
		)
		return response


@frappe.whitelist()
def get_wallet_balance_api(customer: str | None = None, company: str | None = None):
	endpoint = "pcvm_core.pcvm_wallet.api.wallet.get_wallet_balance_api"
	payload = {"customer": customer, "company": company}
	if not customer or not company:
		response = error_response("customer and company are required", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", payload, response, 400, "Failed", customer=customer)
		return response
	return _handle_api(endpoint, payload, customer, lambda: get_wallet_balance(customer, company))


@frappe.whitelist()
def create_wallet_account_api(customer: str | None = None, company: str | None = None):
	endpoint = "pcvm_core.pcvm_wallet.api.wallet.create_wallet_account_api"
	payload = {"customer": customer, "company": company}
	if not customer or not company:
		response = error_response("customer and company are required", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", payload, response, 400, "Failed", customer=customer)
		return response

	def _create():
		doc = create_wallet_account(customer, company)
		return doc.as_dict()

	return _handle_api(endpoint, payload, customer, _create)


@frappe.whitelist()
def credit_wallet_api(
	customer: str | None = None,
	company: str | None = None,
	amount: float | None = None,
	reference_doctype: str | None = None,
	reference_name: str | None = None,
	transaction_type: str = "Refund Credit",
	remarks: str | None = None,
):
	endpoint = "pcvm_core.pcvm_wallet.api.wallet.credit_wallet_api"
	payload = {
		"customer": customer,
		"company": company,
		"amount": amount,
		"reference_doctype": reference_doctype,
		"reference_name": reference_name,
		"transaction_type": transaction_type,
		"remarks": remarks,
	}
	if not all([customer, company, amount, reference_doctype, reference_name]):
		response = error_response("Missing required parameters", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", payload, response, 400, "Failed", customer=customer)
		return response

	def _credit():
		txn = credit_wallet(
			customer=customer,
			company=company,
			amount=float(amount),
			reference_doctype=reference_doctype,
			reference_name=reference_name,
			transaction_type=transaction_type,
			remarks=remarks,
		)
		return txn.as_dict()

	return _handle_api(endpoint, payload, customer, _credit)


@frappe.whitelist()
def reserve_wallet(
	customer: str | None = None,
	company: str | None = None,
	amount: float | None = None,
	reference_doctype: str | None = None,
	reference_name: str | None = None,
	source_channel: str = "POS",
):
	endpoint = "pcvm_core.pcvm_wallet.api.wallet.reserve_wallet"
	payload = {
		"customer": customer,
		"company": company,
		"amount": amount,
		"reference_doctype": reference_doctype,
		"reference_name": reference_name,
		"source_channel": source_channel,
	}
	if not all([customer, company, amount, reference_doctype, reference_name]):
		response = error_response("Missing required parameters", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", payload, response, 400, "Failed", customer=customer)
		return response

	def _reserve():
		hold = create_wallet_hold(
			customer=customer,
			company=company,
			amount=float(amount),
			reference_doctype=reference_doctype,
			reference_name=reference_name,
			source_channel=source_channel,
		)
		balance = get_wallet_balance(customer, company)
		return {"hold_name": hold.name, **balance}

	return _handle_api(endpoint, payload, customer, _reserve)


@frappe.whitelist()
def release_wallet_hold_api(hold_name: str | None = None):
	endpoint = "pcvm_core.pcvm_wallet.api.wallet.release_wallet_hold_api"
	payload = {"hold_name": hold_name}
	if not hold_name:
		response = error_response("hold_name is required", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", payload, response, 400, "Failed")
		return response

	def _release():
		hold = release_wallet_hold(hold_name)
		balance = get_wallet_balance(hold.customer, hold.company)
		return {"hold_name": hold.name, "status": hold.status, **balance}

	return _handle_api(endpoint, payload, None, _release)


@frappe.whitelist()
def consume_wallet_hold_api(
	hold_name: str | None = None,
	reference_doctype: str | None = None,
	reference_name: str | None = None,
):
	endpoint = "pcvm_core.pcvm_wallet.api.wallet.consume_wallet_hold_api"
	payload = {
		"hold_name": hold_name,
		"reference_doctype": reference_doctype,
		"reference_name": reference_name,
	}
	if not all([hold_name, reference_doctype, reference_name]):
		response = error_response("Missing required parameters", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", payload, response, 400, "Failed")
		return response

	def _consume():
		result = consume_wallet_hold(hold_name, reference_doctype, reference_name)
		hold = frappe.get_doc("PCVM Wallet Hold", hold_name)
		balance = get_wallet_balance(hold.customer, hold.company)
		return {**result, **balance}

	return _handle_api(endpoint, payload, None, _consume)


@frappe.whitelist()
def debit_wallet_api(
	customer: str | None = None,
	company: str | None = None,
	amount: float | None = None,
	reference_doctype: str | None = None,
	reference_name: str | None = None,
	transaction_type: str = "Purchase Redemption",
	remarks: str | None = None,
):
	endpoint = "pcvm_core.pcvm_wallet.api.wallet.debit_wallet_api"
	payload = {
		"customer": customer,
		"company": company,
		"amount": amount,
		"reference_doctype": reference_doctype,
		"reference_name": reference_name,
		"transaction_type": transaction_type,
		"remarks": remarks,
	}
	if not all([customer, company, amount, reference_doctype, reference_name]):
		response = error_response("Missing required parameters", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", payload, response, 400, "Failed", customer=customer)
		return response

	def _debit():
		txn = debit_wallet(
			customer=customer,
			company=company,
			amount=float(amount),
			reference_doctype=reference_doctype,
			reference_name=reference_name,
			transaction_type=transaction_type,
			remarks=remarks,
		)
		balance = get_wallet_balance(customer, company)
		return {"transaction": txn.as_dict(), **balance}

	return _handle_api(endpoint, payload, customer, _debit)


@frappe.whitelist()
def wallet_history(customer: str | None = None, company: str | None = None, limit: int = 50):
	endpoint = "pcvm_core.pcvm_wallet.api.wallet.wallet_history"
	payload = {"customer": customer, "company": company, "limit": limit}
	if not customer or not company:
		response = error_response("customer and company are required", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", payload, response, 400, "Failed", customer=customer)
		return response

	def _history():
		transactions = get_wallet_history(customer, company, int(limit))
		balance = get_wallet_balance(customer, company)
		return {"transactions": transactions, **balance}

	return _handle_api(endpoint, payload, customer, _history)


@frappe.whitelist()
def backfill_pos_invoice_wallet_api(pos_invoice: str | None = None):
	endpoint = "pcvm_core.pcvm_wallet.api.wallet.backfill_pos_invoice_wallet_api"
	payload = {"pos_invoice": pos_invoice}
	if not pos_invoice:
		response = error_response("pos_invoice is required", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", payload, response, 400, "Failed")
		return response

	def _backfill():
		from pcvm_core.pcvm_wallet.services.wallet_pos_integration import backfill_pos_invoice_wallet

		return backfill_pos_invoice_wallet(pos_invoice)

	return _handle_api(endpoint, payload, None, _backfill)
