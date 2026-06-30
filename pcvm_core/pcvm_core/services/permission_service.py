# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

"""Role and permission helpers."""

import frappe

from pcvm_core.pcvm_core.utils.constants import PCVM_ROLES


def has_pcvm_role(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	user_roles = set(frappe.get_roles(user))
	return bool(user_roles.intersection(PCVM_ROLES))


def has_role(user: str, *roles: str) -> bool:
	if user == "Administrator":
		return True
	user_roles = set(frappe.get_roles(user))
	return any(role in user_roles for role in roles)


def can_access_api(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	return has_role(user, "PCVM Administrator", "PCVM Manager", "PCVM API User")


def can_read_audit(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	return has_role(user, "PCVM Administrator", "PCVM Finance Manager", "PCVM Auditor")
