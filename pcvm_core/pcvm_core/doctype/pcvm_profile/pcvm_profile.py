# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import nowdate

from pcvm_core.pcvm_core.services.audit_service import log_doc_change
from pcvm_core.pcvm_core.utils.constants import MEMBERSHIP_NO_SERIES
from pcvm_core.pcvm_core.utils.validators import validate_company, validate_customer_active


class PCVMProfile(Document):
	def validate(self):
		validate_customer_active(self.customer)
		validate_company(self.company)
		self.validate_unique_customer_company()

	def before_insert(self):
		if not self.pcvm_membership_no:
			self.pcvm_membership_no = self.generate_membership_no()
		if not self.enrollment_date:
			self.enrollment_date = nowdate()

	def after_insert(self):
		action = getattr(frappe.flags, "pcvm_audit_action", None) or "Create"
		log_doc_change(self, action=action, remarks="PCVM Profile created")

	def on_update(self):
		if not self.is_new():
			log_doc_change(self, action="Update", remarks="PCVM Profile updated")

	def validate_unique_customer_company(self):
		filters = {"customer": self.customer, "company": self.company}
		if self.name:
			filters["name"] = ["!=", self.name]

		if frappe.db.exists("PCVM Profile", filters):
			frappe.throw(
				_("A PCVM Profile already exists for Customer {0} and Company {1}").format(
					self.customer, self.company
				)
			)

	def generate_membership_no(self) -> str:
		from frappe.model.naming import make_autoname

		return make_autoname(MEMBERSHIP_NO_SERIES)
