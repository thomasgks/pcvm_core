# Copyright (c) 2026, Printechs and contributors
# For license information, please see license.txt

"""PCVM Core custom exceptions."""


class PCVMError(Exception):
	"""Base PCVM exception."""

	def __init__(self, message: str, error_code: str | None = None):
		self.message = message
		self.error_code = error_code
		super().__init__(message)


class PCVMModuleDisabledError(PCVMError):
	"""Raised when a PCVM module is not enabled."""

	def __init__(self, module_name: str):
		super().__init__(
			f"Module '{module_name}' is not enabled.",
			error_code="MODULE_DISABLED",
		)


class PCVMValidationError(PCVMError):
	"""Raised for PCVM validation failures."""

	def __init__(self, message: str):
		super().__init__(message, error_code="VALIDATION_ERROR")
