# Copyright (c) 2026, Printechs and contributors
# Phase 1 wallet tests — run via: bench --site demo execute pcvm_core.pcvm_wallet.tests.test_wallet.run_wallet_tests

import frappe
from frappe.utils import flt

from pcvm_core.pcvm_core.api.customer import create_pcvm_profile
from pcvm_core.pcvm_wallet.api.wallet import (
	consume_wallet_hold_api,
	create_wallet_account_api,
	credit_wallet_api,
	debit_wallet_api,
	get_wallet_balance_api,
	release_wallet_hold_api,
	reserve_wallet,
	wallet_history,
)
from pcvm_core.pcvm_wallet.services.wallet_hold_service import expire_wallet_holds


def run_wallet_tests():
	results = []

	def record(name, passed, detail=""):
		results.append({"test": name, "passed": passed, "detail": detail})
		status = "PASS" if passed else "FAIL"
		print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))

	company = frappe.db.get_value("Company", {}, "name")
	if not company:
		record("Setup company", False, "No company found")
		return results

	customer = frappe.db.get_value("Customer", {"disabled": 0}, "name")
	if not customer:
		customer = frappe.get_doc(
			{"doctype": "Customer", "customer_name": "PCVM Wallet Test Customer", "customer_type": "Individual"}
		)
		customer.insert(ignore_permissions=True)
		customer = customer.name

	# Enable wallet at all levels
	pcvm_settings = frappe.get_single("PCVM Settings")
	pcvm_settings.enable_pcvm = 1
	pcvm_settings.enable_wallet = 1
	pcvm_settings.save(ignore_permissions=True)

	if frappe.db.exists("PCVM Module License", "Wallet"):
		frappe.db.set_value("PCVM Module License", "Wallet", {"enabled": 1, "status": "Active"})

	wallet_settings = frappe.get_single("PCVM Wallet Settings")
	wallet_settings.enable_wallet = 1
	liability = _get_or_create_liability_account(company)
	wallet_settings.wallet_liability_account = liability
	wallet_settings.wallet_reservation_timeout_minutes = 15
	wallet_settings.save(ignore_permissions=True)

	# Ensure PCVM Profile with wallet enabled
	profile_name = frappe.db.get_value("PCVM Profile", {"customer": customer, "company": company}, "name")
	if not profile_name:
		create_pcvm_profile(customer=customer, company=company, enrollment_source="API")
		profile_name = frappe.db.get_value("PCVM Profile", {"customer": customer, "company": company}, "name")

	frappe.db.set_value("PCVM Profile", profile_name, {"status": "Active", "wallet_enabled": 1})

	# Clean prior wallet data
	_cleanup_wallet_data(customer, company)

	# 1. Wallet Settings
	try:
		settings = frappe.get_single("PCVM Wallet Settings")
		record("Wallet Settings works", bool(settings.name) and settings.enable_wallet)
	except Exception as exc:
		record("Wallet Settings works", False, str(exc))

	# 2. Create wallet account
	create_result = create_wallet_account_api(customer=customer, company=company)
	record(
		"Wallet Account created",
		create_result.get("success") and create_result.get("data", {}).get("wallet_number"),
		str(create_result.get("message")),
	)

	# 3. Duplicate blocked
	dup_result = create_wallet_account_api(customer=customer, company=company)
	record("Duplicate wallet account blocked", not dup_result.get("success"))

	# 4. Credit wallet
	credit_result = credit_wallet_api(
		customer=customer,
		company=company,
		amount=500,
		reference_doctype="Sales Invoice",
		reference_name="SI-RET-TEST-001",
		transaction_type="Refund Credit",
		remarks="Test refund",
	)
	balance_after_credit = flt(credit_result.get("data", {}).get("balance_after", 0))
	record("Credit wallet API increases balance", credit_result.get("success") and balance_after_credit == 500)

	# 5. Get balance
	balance_result = get_wallet_balance_api(customer=customer, company=company)
	current = flt(balance_result.get("data", {}).get("current_balance", 0))
	record("Get wallet balance API", balance_result.get("success") and current == 500, f"balance={current}")

	# 6. Debit greater than available rejected
	debit_fail = debit_wallet_api(
		customer=customer,
		company=company,
		amount=600,
		reference_doctype="Sales Invoice",
		reference_name="SI-FAIL-001",
		transaction_type="Purchase Redemption",
	)
	record("Debit over balance rejected", not debit_fail.get("success"))

	# 7. Reserve wallet
	reserve_result = reserve_wallet(
		customer=customer,
		company=company,
		amount=150,
		reference_doctype="POS Invoice",
		reference_name="POS-DRAFT-001",
		source_channel="POS",
	)
	hold_name = reserve_result.get("data", {}).get("hold_name")
	available_after_reserve = flt(reserve_result.get("data", {}).get("available_balance", 0))
	record(
		"Reserve wallet creates hold",
		reserve_result.get("success") and hold_name and available_after_reserve == 350,
		f"available={available_after_reserve}",
	)

	# 8. Release hold
	if hold_name:
		release_result = release_wallet_hold_api(hold_name=hold_name)
		available_after_release = flt(release_result.get("data", {}).get("available_balance", 0))
		record(
			"Release hold restores available balance",
			release_result.get("success") and available_after_release == 500,
			f"available={available_after_release}",
		)
	else:
		record("Release hold restores available balance", False, "No hold created")

	# Re-reserve for consume test
	reserve_result2 = reserve_wallet(
		customer=customer,
		company=company,
		amount=100,
		reference_doctype="POS Invoice",
		reference_name="POS-DRAFT-002",
		source_channel="POS",
	)
	hold_name2 = reserve_result2.get("data", {}).get("hold_name")

	# 9. Consume hold
	if hold_name2:
		consume_result = consume_wallet_hold_api(
			hold_name=hold_name2,
			reference_doctype="Sales Invoice",
			reference_name="SI-0001",
		)
		balance_after_consume = flt(consume_result.get("data", {}).get("current_balance", 0))
		record(
			"Consume hold creates debit transaction",
			consume_result.get("success") and balance_after_consume == 400,
			f"balance={balance_after_consume}",
		)
	else:
		record("Consume hold creates debit transaction", False, "No hold created")

	# 10. Debit wallet directly
	debit_result = debit_wallet_api(
		customer=customer,
		company=company,
		amount=100,
		reference_doctype="Sales Invoice",
		reference_name="SI-0002",
		transaction_type="Purchase Redemption",
	)
	balance_after_debit = flt(debit_result.get("data", {}).get("current_balance", 0))
	record(
		"Debit wallet API decreases balance",
		debit_result.get("success") and balance_after_debit == 300,
		f"balance={balance_after_debit}",
	)

	# 11. Wallet history
	history_result = wallet_history(customer=customer, company=company)
	txn_count = len(history_result.get("data", {}).get("transactions", []))
	record("Wallet history API returns transactions", history_result.get("success") and txn_count >= 2)

	# 12. Audit logs
	audit_count = frappe.db.count(
		"PCVM Audit Log",
		{"module": "Wallet", "customer": customer},
	)
	record("Audit logs created", audit_count > 0, f"count={audit_count}")

	# 13. API logs
	api_log_count = frappe.db.count(
		"PCVM API Log",
		{"endpoint": ["like", "%pcvm_wallet%"], "customer": customer},
	)
	record("API logs created", api_log_count > 0, f"count={api_log_count}")

	# 14. Reports exist
	for report in ("Wallet Balance Report", "Wallet Transaction Report", "Wallet Liability Report"):
		record(f"Report {report} exists", bool(frappe.db.exists("Report", report)))

	# 15. Scheduler expire holds
	try:
		expire_wallet_holds()
		record("Scheduler expire holds runs", True)
	except Exception as exc:
		record("Scheduler expire holds runs", False, str(exc))

	# 16. No loyalty/voucher logic
	import os

	app_root = frappe.get_app_path("pcvm_core")
	forbidden = []
	for root, _dirs, files in os.walk(app_root):
		for f in files:
			if f.endswith(".py") and any(
				x in f.lower() for x in ("loyalty_point", "gift_voucher", "campaign_run", "coupon_redeem", "membership_tier")
			):
				forbidden.append(f)
	record("No loyalty/voucher logic added", not forbidden, str(forbidden))

	passed = sum(1 for r in results if r["passed"])
	print(f"\n=== {passed}/{len(results)} wallet tests passed ===")
	return results


def _cleanup_wallet_data(customer, company):
	account = frappe.db.get_value("PCVM Wallet Account", {"customer": customer, "company": company}, "name")
	if not account:
		return

	for hold in frappe.get_all("PCVM Wallet Hold", filters={"wallet_account": account}, pluck="name"):
		frappe.delete_doc("PCVM Wallet Hold", hold, force=True, ignore_permissions=True)

	for txn in frappe.get_all("PCVM Wallet Transaction", filters={"wallet_account": account}, pluck="name"):
		frappe.delete_doc("PCVM Wallet Transaction", txn, force=True, ignore_permissions=True)

	for adj in frappe.get_all(
		"PCVM Wallet Adjustment", filters={"wallet_account": account}, pluck="name"
	):
		frappe.delete_doc("PCVM Wallet Adjustment", adj, force=True, ignore_permissions=True)

	frappe.delete_doc("PCVM Wallet Account", account, force=True, ignore_permissions=True)


def _get_or_create_liability_account(company):
	existing = frappe.db.get_value(
		"Account",
		{"company": company, "account_name": "Customer Wallet Liability"},
		"name",
	)
	if existing:
		return existing

	parent = frappe.db.get_value(
		"Account",
		{"company": company, "is_group": 1, "account_name": ["like", "%Accounts Payable%"]},
		"name",
	)
	if not parent:
		parent = frappe.db.get_value(
			"Account",
			{"company": company, "root_type": "Liability", "is_group": 1},
			"name",
		)
	if not parent:
		frappe.throw("No liability group account found for wallet tests")

	account = frappe.get_doc(
		{
			"doctype": "Account",
			"account_name": "Customer Wallet Liability",
			"company": company,
			"parent_account": parent,
			"is_group": 0,
		}
	)
	account.insert(ignore_permissions=True)
	return account.name
