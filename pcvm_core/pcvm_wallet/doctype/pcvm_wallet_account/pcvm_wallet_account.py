# Copyright (c) 2026, Printechs and contributors

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, nowdate

from pcvm_core.pcvm_core.services.audit_service import log_doc_change
from pcvm_core.pcvm_core.utils.validators import validate_company, validate_customer_active
from pcvm_core.pcvm_wallet.utils.constants import WALLET_NO_SERIES


class PCVMWalletAccount(Document):
	def validate(self):
		validate_customer_active(self.customer)
		validate_company(self.company)
		self.validate_unique_customer_company()
		self.validate_pcvm_profile()
		self.set_available_balance()
		self.validate_balance_limits()

	def before_insert(self):
		if not self.wallet_number:
			from frappe.model.naming import make_autoname

			self.wallet_number = make_autoname(WALLET_NO_SERIES)
		if not self.activation_date:
			self.activation_date = nowdate()
		if not self.currency:
			self.currency = frappe.db.get_value("Company", self.company, "default_currency")
		if not self.pcvm_profile:
			self.pcvm_profile = frappe.db.get_value(
				"PCVM Profile",
				{"customer": self.customer, "company": self.company},
				"name",
			)

	def after_insert(self):
		action = getattr(frappe.flags, "pcvm_audit_action", None) or "Create"
		log_doc_change(self, action=action, module="Wallet", remarks="Wallet Account created")

	def on_update(self):
		if not self.is_new():
			log_doc_change(self, action="Update", module="Wallet", remarks="Wallet Account updated")

	def validate_unique_customer_company(self):
		filters = {"customer": self.customer, "company": self.company}
		if self.name:
			filters["name"] = ["!=", self.name]
		if frappe.db.exists("PCVM Wallet Account", filters):
			frappe.throw(
				_("A Wallet Account already exists for Customer {0} and Company {1}").format(
					self.customer, self.company
				)
			)

	def validate_pcvm_profile(self):
		profile = frappe.db.get_value(
			"PCVM Profile",
			{"customer": self.customer, "company": self.company},
			["name", "status", "wallet_enabled"],
			as_dict=True,
		)
		if not profile:
			frappe.throw(_("Customer must have an active PCVM Profile"))
		if profile.status != "Active":
			frappe.throw(_("PCVM Profile must be Active"))
		if not profile.wallet_enabled:
			frappe.throw(_("Wallet is not enabled on the customer's PCVM Profile"))

	def set_available_balance(self):
		self.available_balance = flt(self.current_balance) - flt(self.reserved_balance)

	def validate_balance_limits(self):
		settings = frappe.get_single("PCVM Wallet Settings")
		if flt(self.current_balance) < 0 and not settings.allow_negative_balance:
			frappe.throw(_("Current Balance cannot be negative"))
		if settings.max_wallet_balance and flt(self.current_balance) > flt(settings.max_wallet_balance):
			frappe.throw(_("Current Balance exceeds maximum wallet balance limit"))
