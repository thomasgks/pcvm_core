# Copyright (c) 2026, Printechs and contributors

"""Use readable naming series for PCVM Wallet Transaction IDs."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

WALLET_TXN_SERIES = "WTXN-.YYYY.-"


def execute():
	_ensure_naming_series()
	_set_autoname()
	_add_naming_series_field()
	frappe.clear_cache(doctype="PCVM Wallet Transaction")


def _ensure_naming_series():
	if frappe.db.exists("Series", WALLET_TXN_SERIES):
		return
	frappe.db.sql("INSERT INTO `tabSeries` (`name`, `current`) VALUES (%s, 0)", (WALLET_TXN_SERIES,))


def _set_autoname():
	make_property_setter(
		"PCVM Wallet Transaction",
		None,
		"autoname",
		"naming_series:",
		"Data",
		for_doctype=True,
		validate_fields_for_doctype=False,
	)
	make_property_setter(
		"PCVM Wallet Transaction",
		None,
		"naming_rule",
		'By "Naming Series" field',
		"Data",
		for_doctype=True,
		validate_fields_for_doctype=False,
	)


def _add_naming_series_field():
	create_custom_fields(
		{
			"PCVM Wallet Transaction": [
				{
					"fieldname": "naming_series",
					"label": "Series",
					"fieldtype": "Select",
					"options": WALLET_TXN_SERIES,
					"default": WALLET_TXN_SERIES,
					"insert_after": "wallet_account",
					"reqd": 1,
					"no_copy": 1,
					"set_only_once": 1,
				}
			]
		},
		update=True,
		ignore_validate=True,
	)
