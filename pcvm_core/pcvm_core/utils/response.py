# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

"""Standard API response helpers."""


def success_response(message: str, data=None, status_code: int = 200) -> dict:
	response = {
		"success": True,
		"message": message,
	}
	if data is not None:
		response["data"] = data
	if status_code != 200:
		response["status_code"] = status_code
	return response


def error_response(message: str, error_code: str | None = None, status_code: int = 400) -> dict:
	response = {
		"success": False,
		"message": message,
		"status_code": status_code,
	}
	if error_code:
		response["error_code"] = error_code
	return response
