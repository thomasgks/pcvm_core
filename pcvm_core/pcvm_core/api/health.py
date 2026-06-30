# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

import frappe

from pcvm_core.pcvm_core.utils.response import success_response


@frappe.whitelist(allow_guest=True)
def ping():
	return success_response("PCVM Core is running")
