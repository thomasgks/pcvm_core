# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

"""Notification queue service."""

import frappe
from frappe.utils import now_datetime


def queue_notification(
	notification_type: str,
	message: str,
	customer: str | None = None,
	recipient: str | None = None,
	subject: str | None = None,
	scheduled_time=None,
	reference_doctype: str | None = None,
	reference_name: str | None = None,
):
	settings = frappe.get_single("PCVM Settings")
	if not settings.enable_notifications:
		return None

	doc = frappe.get_doc(
		{
			"doctype": "PCVM Notification Queue",
			"notification_type": notification_type,
			"customer": customer,
			"recipient": recipient,
			"subject": subject,
			"message": message,
			"status": "Pending",
			"retry_count": 0,
			"scheduled_time": scheduled_time or now_datetime(),
			"reference_doctype": reference_doctype,
			"reference_name": reference_name,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def process_pending_notifications(limit: int = 50) -> int:
	settings = frappe.get_single("PCVM Settings")
	if not settings.enable_notifications:
		return 0

	pending = frappe.get_all(
		"PCVM Notification Queue",
		filters={"status": "Pending"},
		fields=["name"],
		order_by="scheduled_time asc",
		limit=limit,
	)

	processed = 0
	for row in pending:
		# Phase 0: placeholder — mark as sent without external delivery.
		mark_notification_sent(row.name)
		processed += 1

	return processed


def mark_notification_sent(name: str):
	frappe.db.set_value(
		"PCVM Notification Queue",
		name,
		{"status": "Sent", "sent_time": now_datetime()},
		update_modified=False,
	)


def mark_notification_failed(name: str, increment_retry: bool = True):
	values = {"status": "Failed"}
	if increment_retry:
		retry_count = frappe.db.get_value("PCVM Notification Queue", name, "retry_count") or 0
		values["retry_count"] = retry_count + 1
	frappe.db.set_value("PCVM Notification Queue", name, values, update_modified=False)
