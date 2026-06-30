# Copyright (c) 2026, Printechs and contributors

import frappe


def after_install():
	ensure_pcvm_settings()
	ensure_wallet_bootstrap()
	sync_pcvm_workspace()
	from pcvm_core.setup_pcvm_core import ensure_default_module_licenses, ensure_permissions, ensure_roles

	ensure_roles()
	ensure_permissions()
	ensure_default_module_licenses()


def after_migrate():
	ensure_pcvm_settings()
	ensure_wallet_bootstrap()
	sync_pcvm_workspace()
	from pcvm_core.setup_pcvm_core import ensure_default_module_licenses, ensure_permissions, ensure_roles

	ensure_roles()
	ensure_permissions()
	ensure_default_module_licenses()


def ensure_pcvm_settings():
	if frappe.db.exists("PCVM Settings", "PCVM Settings"):
		return
	doc = frappe.new_doc("PCVM Settings")
	doc.insert(ignore_permissions=True)


def ensure_wallet_bootstrap():
	from pcvm_core.setup_pcvm_wallet import (
		ensure_wallet_custom_fields,
		ensure_wallet_permissions,
		ensure_wallet_settings,
	)

	ensure_wallet_settings()
	ensure_wallet_permissions()
	ensure_wallet_custom_fields()


def sync_pcvm_workspace():
	from frappe.modules.utils import reload_doc

	reload_doc("pcvm_core", "Workspace", "PCVM Core", force=True)
