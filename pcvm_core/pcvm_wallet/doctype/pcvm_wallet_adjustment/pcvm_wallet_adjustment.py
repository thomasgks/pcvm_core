# Copyright (c) 2026, Printechs and contributors

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from pcvm_core.pcvm_core.services.audit_service import log_doc_change



class PCVMWalletAdjustment(Document):
	def validate(self):
		if flt(self.amount) <= 0:
			frappe.throw(_("Amount must be greater than zero"))
		if self.wallet_transaction and self.approval_status != "Posted":
			frappe.throw(_("Wallet Transaction can only be linked when adjustment is Posted"))

	def submit_for_approval(self):
		if self.approval_status != "Draft":
			frappe.throw(_("Only Draft adjustments can be submitted for approval"))
		self.approval_status = "Pending Approval"
		self.save()

	def approve(self):
		if self.approval_status != "Pending Approval":
			frappe.throw(_("Only Pending Approval adjustments can be approved"))
		if not _can_approve_adjustment():
			frappe.throw(_("You are not permitted to approve wallet adjustments"))
		self.approval_status = "Approved"
		self.approved_by = frappe.session.user
		self.approved_on = now_datetime()
		self.save()

	def reject(self):
		if self.approval_status != "Pending Approval":
			frappe.throw(_("Only Pending Approval adjustments can be rejected"))
		if not _can_approve_adjustment():
			frappe.throw(_("You are not permitted to reject wallet adjustments"))
		self.approval_status = "Rejected"
		self.save()

	def post_adjustment(self):
		if self.approval_status != "Approved":
			frappe.throw(_("Only Approved adjustments can be posted"))
		if self.wallet_transaction:
			frappe.throw(_("Adjustment is already posted"))

		from pcvm_core.pcvm_wallet.services.wallet_service import credit_wallet, debit_wallet

		account = frappe.get_doc("PCVM Wallet Account", self.wallet_account)
		if self.adjustment_type == "Credit":
			txn = credit_wallet(
				customer=account.customer,
				company=account.company,
				amount=flt(self.amount),
				reference_doctype="PCVM Wallet Adjustment",
				reference_name=self.name,
				transaction_type="Manual Credit",
				remarks=self.reason,
				source_channel="Manual",
			)
		else:
			txn = debit_wallet(
				customer=account.customer,
				company=account.company,
				amount=flt(self.amount),
				reference_doctype="PCVM Wallet Adjustment",
				reference_name=self.name,
				transaction_type="Manual Debit",
				remarks=self.reason,
				source_channel="Manual",
			)

		self.wallet_transaction = txn.name if isinstance(txn, frappe.model.document.Document) else txn
		self.approval_status = "Posted"
		self.save()

	def after_insert(self):
		log_doc_change(self, action="Create", module="Wallet", remarks="Wallet adjustment created")

	def on_update(self):
		if not self.is_new():
			log_doc_change(self, action="Update", module="Wallet", remarks=f"Wallet adjustment {self.approval_status}")


def _can_approve_adjustment(user=None) -> bool:
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	roles = frappe.get_roles(user)
	return bool({"PCVM Administrator", "PCVM Finance Manager"} & set(roles))
