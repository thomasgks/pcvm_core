# Copyright (c) 2026, Printechs and contributors

"""End-of-day batch GL posting for PCVM Wallet."""

import frappe
from frappe import _
from frappe.utils import cint, flt

from pcvm_core.pcvm_core.services.audit_service import create_audit_log
from pcvm_core.pcvm_wallet.services.wallet_gl_service import get_wallet_gl_settings


def post_wallet_batch_gl_for_sales_posting(entry):
	"""Post net wallet liability JE when POS Sales Posting Entry is posted."""
	settings = get_wallet_gl_settings()
	if not cint(settings.enable_wallet):
		return None
	if (settings.wallet_gl_posting_mode or "End of Day Batch") != "End of Day Batch":
		return None
	if not settings.wallet_liability_account:
		frappe.log_error(
			title="PCVM wallet batch GL skipped",
			message=f"{entry.name}: Wallet Liability Account is not configured",
		)
		return None

	if getattr(entry, "wallet_journal_entry", None):
		return entry.wallet_journal_entry

	company = frappe.db.get_value("POS Profile", entry.pos_profile, "company")
	if not company:
		return None

	pos_profiles = frappe.get_all(
		"POS Profile",
		filters={"warehouse": entry.store},
		pluck="name",
	)
	if not pos_profiles:
		return None

	transactions = _get_unbatched_transactions(company, entry.business_date, pos_profiles)
	if not transactions:
		return None

	total_credit = sum(flt(row.credit_amount) for row in transactions)
	total_debit = sum(flt(row.debit_amount) for row in transactions)
	net_liability = flt(total_credit - total_debit, 2)

	if not net_liability:
		_mark_transactions_batched(transactions, None)
		return None

	receivable = frappe.db.get_value("Company", company, "default_receivable_account")
	if not receivable:
		frappe.throw(_("Default Receivable Account is not set for Company {0}").format(company))

	je = frappe.new_doc("Journal Entry")
	je.voucher_type = "Journal Entry"
	je.posting_date = entry.business_date
	je.company = company
	je.user_remark = _(
		"PCVM Wallet batch GL for store {0} on {1} (Posting Entry {2})"
	).format(entry.store, entry.business_date, entry.name)

	if net_liability > 0:
		je.append(
			"accounts",
			{
				"account": receivable,
				"debit_in_account_currency": net_liability,
			},
		)
		je.append(
			"accounts",
			{
				"account": settings.wallet_liability_account,
				"credit_in_account_currency": net_liability,
			},
		)
	else:
		amount = abs(net_liability)
		je.append(
			"accounts",
			{
				"account": settings.wallet_liability_account,
				"debit_in_account_currency": amount,
			},
		)
		je.append(
			"accounts",
			{
				"account": receivable,
				"credit_in_account_currency": amount,
			},
		)

	je.insert(ignore_permissions=True)
	je.submit()

	_mark_transactions_batched(transactions, je.name)

	create_audit_log(
		reference_doctype="POS Sales Posting Entry",
		reference_name=entry.name,
		action="Wallet Batch GL",
		module="Wallet",
		company=company,
		new_value={
			"journal_entry": je.name,
			"net_liability": net_liability,
			"transaction_count": len(transactions),
		},
		remarks=f"Wallet batch GL posted for {entry.business_date}",
	)

	return je.name


def _get_unbatched_transactions(company, business_date, pos_profiles):
	placeholders = ", ".join(["%s"] * len(pos_profiles))
	return frappe.db.sql(
		f"""
		SELECT wt.name, wt.credit_amount, wt.debit_amount
		FROM `tabPCVM Wallet Transaction` wt
		LEFT JOIN `tabPOS Invoice` pi
			ON wt.reference_doctype = 'POS Invoice' AND wt.reference_name = pi.name
		WHERE wt.company = %s
			AND wt.posting_date = %s
			AND wt.status = 'Posted'
			AND IFNULL(wt.batch_journal_entry, '') = ''
			AND IFNULL(wt.gl_entry_reference, '') = ''
			AND (
				wt.reference_doctype != 'POS Invoice'
				OR pi.pos_profile IN ({placeholders})
			)
		""",
		tuple([company, business_date, *pos_profiles]),
		as_dict=True,
	)


def _mark_transactions_batched(transactions, journal_entry_name):
	for row in transactions:
		frappe.db.set_value(
			"PCVM Wallet Transaction",
			row.name,
			"batch_journal_entry",
			journal_entry_name or "",
			update_modified=False,
		)
