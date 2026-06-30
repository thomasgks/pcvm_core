# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

"""Scheduler logging service."""

import frappe
from frappe.utils import now_datetime


def log_scheduler_start(job_name: str) -> str:
	doc = frappe.get_doc(
		{
			"doctype": "PCVM Scheduler Log",
			"job_name": job_name,
			"execution_start": now_datetime(),
			"status": "Success",
			"retry_count": 0,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def log_scheduler_success(log_name: str, message: str | None = None):
	frappe.db.set_value(
		"PCVM Scheduler Log",
		log_name,
		{
			"execution_end": now_datetime(),
			"status": "Success",
			"message": message,
		},
		update_modified=False,
	)


def log_scheduler_failure(log_name: str, message: str | None = None, increment_retry: bool = True):
	values = {
		"execution_end": now_datetime(),
		"status": "Failed",
		"message": message,
	}
	if increment_retry:
		retry_count = frappe.db.get_value("PCVM Scheduler Log", log_name, "retry_count") or 0
		values["retry_count"] = retry_count + 1
	frappe.db.set_value("PCVM Scheduler Log", log_name, values, update_modified=False)
