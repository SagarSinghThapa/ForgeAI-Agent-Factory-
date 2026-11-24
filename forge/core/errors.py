from enum import Enum
from typing import Optional, Dict, Any


class ErrorTaxonomy(str, Enum):
    VALIDATION_INPUT = "VALIDATION_INPUT"
    SECURITY_VIOLATION = "SECURITY_VIOLATION"
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    TIMEOUT = "TIMEOUT"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    RETRIEVAL_MISS = "RETRIEVAL_MISS"
    PROMPT_DEFECT = "PROMPT_DEFECT"
    HALLUCINATION = "HALLUCINATION"
    WRONG_REFUSAL = "WRONG_REFUSAL"
    STATE_MACHINE_ERROR = "STATE_MACHINE_ERROR"


class ForgeBaseException(Exception):
    """Base exception for all ForgeAI components."""
    def __init__(
        self,
        message: str,
        code: ErrorTaxonomy = ErrorTaxonomy.INTERNAL_ERROR,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error_code": self.code.value,
            "message": self.message,
            "details": self.details,
        }


class ValidationError(ForgeBaseException):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, code=ErrorTaxonomy.VALIDATION_INPUT, details=details)


class SecurityViolationError(ForgeBaseException):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, code=ErrorTaxonomy.SECURITY_VIOLATION, details=details)


class ConcurrencyError(ForgeBaseException):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, code=ErrorTaxonomy.INTERNAL_ERROR, details=details)


# Convenient alias
SecurityError = SecurityViolationError


class TimeoutError(ForgeBaseException):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, code=ErrorTaxonomy.TIMEOUT, details=details)


class StateMachineError(ForgeBaseException):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, code=ErrorTaxonomy.STATE_MACHINE_ERROR, details=details)
