# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

import frappe

from pcvm_core.pcvm_core.services.audit_service import log_api_request
from pcvm_core.pcvm_core.services.module_service import is_module_enabled
from pcvm_core.pcvm_core.services.permission_service import can_access_api
from pcvm_core.pcvm_core.utils.response import error_response, success_response


@frappe.whitelist()
def check_module_enabled(module_name: str | None = None):
	endpoint = "pcvm_core.pcvm_core.api.gateway.check_module_enabled"
	if not can_access_api():
		response = error_response("Not permitted", error_code="PERMISSION_DENIED", status_code=403)
		log_api_request(endpoint, "POST", {"module_name": module_name}, response, 403, "Failed")
		return response

	if not module_name:
		response = error_response("module_name is required", error_code="MISSING_PARAMETER")
		log_api_request(endpoint, "POST", {"module_name": module_name}, response, 400, "Failed")
		return response

	enabled = is_module_enabled(module_name)
	response = success_response(
		f"Module {module_name} is {'enabled' if enabled else 'disabled'}",
		data={"module_name": module_name, "enabled": enabled},
	)
	log_api_request(endpoint, "POST", {"module_name": module_name}, response, 200, "Success")
	return response
