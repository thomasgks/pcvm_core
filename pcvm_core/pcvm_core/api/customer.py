# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import nowdate

from pcvm_core.pcvm_core.services.audit_service import log_api_request
from pcvm_core.pcvm_core.services.permission_service import can_access_api
from pcvm_core.pcvm_core.utils.response import error_response, success_response
from pcvm_core.pcvm_core.utils.validators import validate_company, validate_customer_active


@frappe.whitelist()
def get_pcvm_profile(customer: str | None = None, company: str | None = None):
	endpoint = "pcvm_core.pcvm_core.api.customer.get_pcvm_profile"
	payload = {"customer": customer, "company": company}

	if not can_access_api():
		response = error_response("Not permitted", error_code="PERMISSION_DENIED", status_code=403)
		log_api_request(endpoint, "POST", payload, response, 403, "Failed", customer=customer)
		return response

	if not customer or not company:
		response = error_response("customer and company are required", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", payload, response, 400, "Failed", customer=customer)
		return response

	profile_name = frappe.db.get_value(
		"PCVM Profile",
		{"customer": customer, "company": company},
		"name",
	)
	if not profile_name:
		response = error_response("PCVM Profile not found", error_code="NOT_FOUND", status_code=404)
		log_api_request(endpoint, "POST", payload, response, 404, "Failed", customer=customer)
		return response

	profile = frappe.get_doc("PCVM Profile", profile_name)
	data = profile.as_dict()
	response = success_response("PCVM Profile retrieved", data=data)
	log_api_request(endpoint, "POST", payload, response, 200, "Success", customer=customer)
	return response


@frappe.whitelist()
def create_pcvm_profile(
	customer: str | None = None,
	company: str | None = None,
	enrollment_source: str = "API",
):
	endpoint = "pcvm_core.pcvm_core.api.customer.create_pcvm_profile"
	payload = {
		"customer": customer,
		"company": company,
		"enrollment_source": enrollment_source,
	}

	if not can_access_api():
		response = error_response("Not permitted", error_code="PERMISSION_DENIED", status_code=403)
		log_api_request(endpoint, "POST", payload, response, 403, "Failed", customer=customer)
		return response

	if not customer or not company:
		response = error_response("customer and company are required", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", payload, response, 400, "Failed", customer=customer)
		return response

	try:
		validate_customer_active(customer)
		validate_company(company)

		if frappe.db.exists("PCVM Profile", {"customer": customer, "company": company}):
			response = error_response(
				"PCVM Profile already exists for this Customer and Company",
				error_code="DUPLICATE_PROFILE",
			)
			log_api_request(endpoint, "POST", payload, response, 400, "Failed", customer=customer)
			return response

		settings = frappe.get_single("PCVM Settings")
		doc = frappe.get_doc(
			{
				"doctype": "PCVM Profile",
				"customer": customer,
				"company": company,
				"enrollment_date": nowdate(),
				"enrollment_source": enrollment_source,
				"status": "Active",
				"preferred_language": settings.default_language or "English",
				"wallet_enabled": settings.enable_wallet,
				"loyalty_enabled": settings.enable_loyalty,
				"gift_voucher_enabled": settings.enable_gift_voucher,
				"membership_enabled": settings.enable_membership,
				"campaign_enabled": settings.enable_campaign,
			}
		)
		frappe.flags.pcvm_audit_action = "Create via API"
		doc.insert(ignore_permissions=True)
		frappe.flags.pcvm_audit_action = None

		response = success_response("PCVM Profile created", data=doc.as_dict())
		log_api_request(endpoint, "POST", payload, response, 200, "Success", customer=customer)
		return response

	except frappe.ValidationError as exc:
		response = error_response(str(exc), error_code="VALIDATION_ERROR")
		log_api_request(
			endpoint,
			"POST",
			payload,
			response,
			400,
			"Failed",
			customer=customer,
			error_message=str(exc),
		)
		return response
