# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

"""Scheduled task placeholders for Phase 0."""

import frappe
from frappe.utils import add_days, now_datetime, today

from pcvm_core.pcvm_core.services.notification_service import process_pending_notifications
from pcvm_core.pcvm_core.services.scheduler_service import (
	log_scheduler_failure,
	log_scheduler_start,
	log_scheduler_success,
)
from pcvm_core.pcvm_core.utils.constants import API_LOG_RETENTION_DAYS


def process_notification_queue():
	log_name = log_scheduler_start("process_notification_queue")
	try:
		count = process_pending_notifications()
		log_scheduler_success(log_name, f"Processed {count} notification(s)")
	except Exception as exc:
		frappe.log_error(title="PCVM process_notification_queue failed")
		log_scheduler_failure(log_name, str(exc))


def cleanup_old_api_logs():
	log_name = log_scheduler_start("cleanup_old_api_logs")
	try:
		cutoff = add_days(today(), -API_LOG_RETENTION_DAYS)
		old_logs = frappe.get_all(
			"PCVM API Log",
			filters={"timestamp": ["<", cutoff]},
			pluck="name",
		)
		for name in old_logs:
			frappe.delete_doc("PCVM API Log", name, ignore_permissions=True, force=True)
		log_scheduler_success(log_name, f"Deleted {len(old_logs)} old API log(s)")
	except Exception as exc:
		frappe.log_error(title="PCVM cleanup_old_api_logs failed")
		log_scheduler_failure(log_name, str(exc))


def system_health_check():
	log_name = log_scheduler_start("system_health_check")
	try:
		settings = frappe.get_single("PCVM Settings")
		message = f"PCVM enabled: {settings.enable_pcvm}"
		log_scheduler_success(log_name, message)
	except Exception as exc:
		frappe.log_error(title="PCVM system_health_check failed")
		log_scheduler_failure(log_name, str(exc))
