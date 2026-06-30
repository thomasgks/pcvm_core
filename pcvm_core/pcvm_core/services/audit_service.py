# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

"""Audit logging service."""

import json

import frappe
from frappe.utils import now_datetime


def _serialize(value):
	if value is None:
		return None
	if isinstance(value, (dict, list)):
		return json.dumps(value, default=str, indent=2)
	return str(value)


def create_audit_log(
	reference_doctype: str,
	action: str,
	module: str = "PCVM Core",
	reference_name: str | None = None,
	customer: str | None = None,
	company: str | None = None,
	old_value=None,
	new_value=None,
	remarks: str | None = None,
):
	settings = frappe.get_single("PCVM Settings")
	if not settings.enable_audit_log:
		return None

	doc = frappe.get_doc(
		{
			"doctype": "PCVM Audit Log",
			"reference_doctype": reference_doctype,
			"reference_name": reference_name,
			"action": action,
			"module": module,
			"customer": customer,
			"company": company,
			"old_value": _serialize(old_value),
			"new_value": _serialize(new_value),
			"user": frappe.session.user,
			"timestamp": now_datetime(),
			"ip_address": frappe.local.request_ip if getattr(frappe.local, "request", None) else None,
			"remarks": remarks,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def log_doc_change(doc, action: str, module: str = "PCVM Core", old_doc=None, remarks: str | None = None):
	customer = getattr(doc, "customer", None)
	company = getattr(doc, "company", None)
	old_data = old_doc.as_dict() if old_doc else None
	new_data = doc.as_dict()
	return create_audit_log(
		reference_doctype=doc.doctype,
		reference_name=doc.name,
		action=action,
		module=module,
		customer=customer,
		company=company,
		old_value=old_data,
		new_value=new_data,
		remarks=remarks,
	)


def log_api_request(
	endpoint: str,
	method: str,
	request_payload=None,
	response_payload=None,
	status_code: int | None = None,
	status: str = "Success",
	source_system: str | None = None,
	customer: str | None = None,
	error_message: str | None = None,
):
	settings = frappe.get_single("PCVM Settings")
	if not settings.get("enable_api_gateway"):
		return None

	doc = frappe.get_doc(
		{
			"doctype": "PCVM API Log",
			"endpoint": endpoint,
			"method": method,
			"request_payload": _serialize(request_payload),
			"response_payload": _serialize(response_payload),
			"status_code": status_code,
			"status": status,
			"source_system": source_system,
			"user": frappe.session.user,
			"customer": customer,
			"timestamp": now_datetime(),
			"error_message": error_message,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name
