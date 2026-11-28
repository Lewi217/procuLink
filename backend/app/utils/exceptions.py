"""
Custom exceptions and standard response models for the ProcuLink project.
"""
from typing import Any, Dict, Generic, Optional, TypeVar
from pydantic import BaseModel

T = TypeVar("T")

class ErrorDetail(BaseModel):
    code: str
    message: str
    fields: Optional[Dict[str, str]] = None

class APIResponse(BaseModel, Generic[T]):
    success: bool
    message: Optional[str] = None
    data: Optional[T] = None
    meta: Optional[Dict[str, Any]] = None
    error: Optional[ErrorDetail] = None

def create_success_response(message: Optional[str] = None, data: Any = None, meta: Optional[Dict[str, Any]] = None) -> dict:
    """Backwards-compatible alias for app.utils.responses.ok()."""
    from app.utils.responses import ok
    return ok(data=data, meta=meta, message=message)

class BaseAppException(Exception):
    """Base exception for all custom API exceptions"""
    def __init__(
        self, 
        status_code: int, 
        code: str, 
        message: str, 
        fields: Optional[Dict[str, str]] = None, 
        meta: Optional[Dict[str, Any]] = None
    ):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.fields = fields
        self.meta = meta
        
        self.error_dict = {
            "code": self.code,
            "message": self.message,
        }
        if self.fields:
            self.error_dict["fields"] = self.fields
            
        super().__init__(self.message)

    def to_response_dict(self) -> dict:
        return {
            "success": False,
            "data": None,
            "meta": self.meta,
            "error": self.error_dict
        }

# 400 Bad Request
class ValidationError(BaseAppException):
    def __init__(self, message: str, fields: Optional[Dict[str, str]] = None, meta: Optional[Dict[str, Any]] = None):
        super().__init__(status_code=400, code="VALIDATION_ERROR", message=message, fields=fields, meta=meta)

# 401 Unauthorized
class UnauthorizedError(BaseAppException):
    def __init__(self, message: str, meta: Optional[Dict[str, Any]] = None):
        super().__init__(status_code=401, code="UNAUTHORIZED", message=message, meta=meta)

class InvalidCredentialsError(BaseAppException):
    def __init__(self, message: str, meta: Optional[Dict[str, Any]] = None):
        super().__init__(status_code=401, code="INVALID_CREDENTIALS", message=message, meta=meta)

class InvalidRefreshTokenError(BaseAppException):
    def __init__(self, message: str, meta: Optional[Dict[str, Any]] = None):
        super().__init__(status_code=401, code="INVALID_REFRESH_TOKEN", message=message, meta=meta)

class RefreshTokenExpiredError(BaseAppException):
    def __init__(self, message: str, meta: Optional[Dict[str, Any]] = None):
        super().__init__(status_code=401, code="REFRESH_TOKEN_EXPIRED", message=message, meta=meta)

# 403 Forbidden
class ForbiddenError(BaseAppException):
    def __init__(self, message: str, meta: Optional[Dict[str, Any]] = None):
        super().__init__(status_code=403, code="FORBIDDEN", message=message, meta=meta)

# 404 Not Found
class NotFoundError(BaseAppException):
    def __init__(self, message: str, meta: Optional[Dict[str, Any]] = None):
        super().__init__(status_code=404, code="NOT_FOUND", message=message, meta=meta)

# 409 Conflict
class DuplicateResourceError(BaseAppException):
    def __init__(self, message: str, meta: Optional[Dict[str, Any]] = None):
        super().__init__(status_code=409, code="DUPLICATE_RESOURCE", message=message, meta=meta)

# 429 Too Many Requests
class RateLimitedError(BaseAppException):
    def __init__(self, message: str, meta: Optional[Dict[str, Any]] = None):
        super().__init__(status_code=429, code="RATE_LIMITED", message=message, meta=meta)

# 500 Internal Server Error
class InternalServerError(BaseAppException):
    def __init__(self, message: str, meta: Optional[Dict[str, Any]] = None):
        super().__init__(status_code=500, code="INTERNAL_ERROR", message=message, meta=meta)


# ---------------------------------------------------------------------------
# Domain-specific error codes (see "Error Codes Reference" in docs/backend.md)
# ---------------------------------------------------------------------------
class PhoneAlreadyRegisteredError(BaseAppException):
    def __init__(self, message: str = "Phone number is already registered"):
        super().__init__(
            status_code=409, code="PHONE_ALREADY_REGISTERED", message=message,
            fields={"phoneNumber": "Already in use"},
        )


class AccountLockedError(BaseAppException):
    def __init__(self, message: str = "Too many failed login attempts. Try again later."):
        super().__init__(status_code=423, code="ACCOUNT_LOCKED", message=message)


class InvalidOTPError(BaseAppException):
    def __init__(self, message: str = "The code you entered is invalid."):
        super().__init__(status_code=400, code="INVALID_OTP", message=message)


class OTPExpiredError(BaseAppException):
    def __init__(self, message: str = "The code has expired. Request a new one."):
        super().__init__(status_code=410, code="OTP_EXPIRED", message=message)


class PoolAlreadyLockedError(BaseAppException):
    def __init__(self, message: str = "The pool is already locked."):
        super().__init__(status_code=409, code="POOL_ALREADY_LOCKED", message=message)


class NoActivePoolError(BaseAppException):
    def __init__(self, message: str = "No open pool exists for the requested catalog item."):
        super().__init__(status_code=404, code="NO_ACTIVE_POOL", message=message)


class NoMatchingCatalogItemError(BaseAppException):
    def __init__(self, message: str = "Could not confidently match any catalog item."):
        super().__init__(status_code=400, code="NO_MATCHING_CATALOG_ITEM", message=message)


class ParseFailedError(BaseAppException):
    def __init__(self, message: str = "Could not confidently parse the input. Please try rephrasing or select a catalog item manually."):
        super().__init__(status_code=422, code="PARSE_FAILED", message=message)
