# Copyright (c) 2026, Printechs and contributors

"""Wallet GL posting mode helpers."""

import frappe
from frappe.utils import cint


def get_wallet_gl_settings():
	return frappe.get_single("PCVM Wallet Settings")


def should_skip_wallet_gl(source_channel: str | None = None, explicit_skip_gl: bool | None = None) -> bool:
	"""Return True when wallet GL should be deferred or skipped."""
	if explicit_skip_gl is not None:
		return explicit_skip_gl

	settings = get_wallet_gl_settings()
	if cint(settings.skip_wallet_gl):
		return True

	if (settings.wallet_gl_posting_mode or "End of Day Batch") == "End of Day Batch":
		return True

	return False
