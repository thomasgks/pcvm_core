# Copyright (c) 2026, Printechs and contributors

import frappe
from frappe import _
from frappe.model.document import Document

from pcvm_core.pcvm_core.services.audit_service import log_doc_change


class PCVMWalletSettings(Document):
	def validate(self):
		if self.enable_wallet and not self.wallet_liability_account:
			frappe.throw(_("Wallet Liability Account is mandatory when Wallet is enabled"))
		if self.wallet_reservation_timeout_minutes is not None and self.wallet_reservation_timeout_minutes <= 0:
			frappe.throw(_("Wallet Reservation Timeout must be greater than zero"))

	def on_update(self):
		log_doc_change(self, action="Update", module="Wallet", remarks="PCVM Wallet Settings updated")
