# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

"""Module activation and licensing service."""

import frappe
from frappe import _
from frappe.utils import getdate, today

from pcvm_core.pcvm_core.utils.constants import MODULE_NAMES, MODULE_SETTINGS_MAP
from pcvm_core.pcvm_core.utils.exceptions import PCVMModuleDisabledError


def _get_settings():
	return frappe.get_single("PCVM Settings")


def is_module_enabled(module_name: str) -> bool:
	if module_name not in MODULE_NAMES:
		return False

	settings = _get_settings()
	if not settings.enable_pcvm:
		return False

	settings_field = MODULE_SETTINGS_MAP.get(module_name)
	if settings_field and not settings.get(settings_field):
		return False

	license_row = frappe.db.get_value(
		"PCVM Module License",
		{"module_name": module_name, "enabled": 1},
		["name", "status", "license_expiry_date"],
		as_dict=True,
	)
	if license_row:
		if license_row.status != "Active":
			return False
		if license_row.license_expiry_date and getdate(license_row.license_expiry_date) < getdate(today()):
			return False

	return True


def validate_module_access(module_name: str):
	if not is_module_enabled(module_name):
		frappe.throw(
			_("Module {0} is not enabled or licensed").format(module_name),
			exc=PCVMModuleDisabledError,
		)


def get_enabled_modules() -> list[str]:
	return [module for module in MODULE_NAMES if is_module_enabled(module)]


def get_customer_enabled_modules(customer: str, company: str) -> list[str]:
	if not frappe.db.exists(
		"PCVM Profile",
		{"customer": customer, "company": company, "status": "Active"},
	):
		return []

	profile = frappe.db.get_value(
		"PCVM Profile",
		{"customer": customer, "company": company},
		[
			"wallet_enabled",
			"loyalty_enabled",
			"gift_voucher_enabled",
			"membership_enabled",
			"campaign_enabled",
		],
		as_dict=True,
	)
	if not profile:
		return []

	profile_module_map = {
		"Wallet": "wallet_enabled",
		"Loyalty": "loyalty_enabled",
		"Gift Voucher": "gift_voucher_enabled",
		"Membership": "membership_enabled",
		"Campaign": "campaign_enabled",
	}

	enabled = []
	for module_name, fieldname in profile_module_map.items():
		if profile.get(fieldname) and is_module_enabled(module_name):
			enabled.append(module_name)

	for module_name in ("Coupon", "Cashback", "Portal", "Mobile API"):
		if is_module_enabled(module_name):
			enabled.append(module_name)

	return enabled
