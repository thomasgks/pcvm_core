# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

"""PCVM Core constants."""

MODULE_NAMES = (
	"Wallet",
	"Loyalty",
	"Gift Voucher",
	"Coupon",
	"Membership",
	"Campaign",
	"Cashback",
	"Portal",
	"Mobile API",
)

MODULE_SETTINGS_MAP = {
	"Wallet": "enable_wallet",
	"Loyalty": "enable_loyalty",
	"Gift Voucher": "enable_gift_voucher",
	"Coupon": "enable_coupon",
	"Membership": "enable_membership",
	"Campaign": "enable_campaign",
	"Cashback": "enable_cashback",
	"Portal": "enable_customer_portal",
	"Mobile API": "enable_mobile_api",
}

ENROLLMENT_SOURCES = ("ERPNext", "POS", "E-Commerce", "Mobile", "API", "Import")
PROFILE_STATUSES = ("Active", "Suspended", "Closed")
EDITIONS = ("Starter", "Standard", "Professional", "Enterprise")
NOTIFICATION_TYPES = ("SMS", "Email", "Push", "WhatsApp")
NOTIFICATION_STATUSES = ("Pending", "Sent", "Failed", "Cancelled")
API_METHODS = ("GET", "POST", "PUT", "DELETE")
API_STATUSES = ("Success", "Failed")
SCHEDULER_STATUSES = ("Success", "Failed")
LICENSE_STATUSES = ("Active", "Expired", "Suspended")

MEMBERSHIP_NO_SERIES = "PCVM-.#####"
API_LOG_RETENTION_DAYS = 90

PCVM_ROLES = (
	"PCVM Administrator",
	"PCVM Manager",
	"PCVM Finance Manager",
	"PCVM Marketing Manager",
	"PCVM Store Manager",
	"PCVM Cashier",
	"PCVM Auditor",
	"PCVM API User",
)
