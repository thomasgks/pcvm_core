# Copyright (c) 2026, Printechs and contributors

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from pcvm_core.pcvm_core.services.audit_service import log_doc_change


class PCVMWalletHold(Document):
	def validate(self):
		if self.is_new() and self.status == "Active":
			self.validate_hold_amount()

	def validate_hold_amount(self):
		account = frappe.get_doc("PCVM Wallet Account", self.wallet_account)
		available = flt(account.current_balance) - flt(account.reserved_balance)
		if flt(self.hold_amount) > available:
			frappe.throw(_("Hold amount cannot exceed available balance"))

	def after_insert(self):
		log_doc_change(self, action="Create", module="Wallet", remarks="Wallet hold created")

	def on_update(self):
		if not self.is_new():
			log_doc_change(self, action="Update", module="Wallet", remarks=f"Wallet hold {self.status}")
