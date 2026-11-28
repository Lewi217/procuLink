import re
import uuid
from datetime import datetime
from typing import Optional, Union

from pydantic import EmailStr, Field, field_validator, model_validator

from app.models.user import UserRole, AccountType, BusinessType
from app.utils.responses import CamelModel


_KE_PHONE = re.compile(r"^\+254(7|1)\d{8}$")


def normalize_phone(value: str) -> str:
    """Normalise Kenyan mobile numbers to E.164: 0712345678 / 254712345678 / +254 712 345 678 → +254712345678."""
    digits = re.sub(r"[\s\-()]", "", value or "")
    if digits.startswith("+"):
        digits = digits[1:]
    if digits.startswith("0") and len(digits) == 10:
        digits = "254" + digits[1:]
    elif len(digits) == 9 and digits[0] in "71":
        digits = "254" + digits
    phone = "+" + digits
    if not _KE_PHONE.match(phone):
        raise ValueError("Enter a valid Kenyan mobile number, e.g. +254712345678")
    return phone


class _PhoneMixin:
    @field_validator("phone_number", mode="before", check_fields=False)
    @classmethod
    def _norm_phone(cls, v):
        return normalize_phone(v) if v else v


# ---------------------------------------------------------------------------
# Auth requests
# ---------------------------------------------------------------------------
class RegisterRequest(_PhoneMixin, CamelModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    business_name: Optional[str] = Field(None, max_length=255)
    phone_number: str
    email: Optional[EmailStr] = None
    role: UserRole = UserRole.MANUFACTURER
    county: Optional[str] = Field(None, max_length=100)
    business_type: Optional[BusinessType] = None
    password: str = Field(..., min_length=8, max_length=128)

    @model_validator(mode="before")
    @classmethod
    def _legacy(cls, data):
        if isinstance(data, dict):
            # Older clients sent role=BUYER and company_name
            if str(data.get("role", "")).upper() == "BUYER":
                data["role"] = "MANUFACTURER"
            if not data.get("businessName") and data.get("company_name"):
                data["businessName"] = data["company_name"]
        return data

    @field_validator("role")
    @classmethod
    def _no_self_admin(cls, v):
        if v == UserRole.ADMIN:
            raise ValueError("Cannot self-register as ADMIN")
        return v


class RegisterSmsOnlyRequest(_PhoneMixin, CamelModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone_number: str
    role: UserRole = UserRole.MANUFACTURER
    county: Optional[str] = None
    account_type: AccountType = AccountType.SMS_ONLY


class LoginRequest(CamelModel):
    """Log in with phone number (preferred) or email."""
    phone_number: Optional[str] = None
    email: Optional[str] = None
    password: str

    @model_validator(mode="after")
    def _one_identifier(self):
        if not self.phone_number and not self.email:
            raise ValueError("Provide phoneNumber or email")
        if self.phone_number:
            self.phone_number = normalize_phone(self.phone_number)
        return self


class RefreshRequest(CamelModel):
    refresh_token: str


class LogoutRequest(CamelModel):
    refresh_token: Optional[str] = None


class ForgotPasswordRequest(_PhoneMixin, CamelModel):
    phone_number: str


class ResetPasswordRequest(_PhoneMixin, CamelModel):
    phone_number: str
    otp: str = Field(..., min_length=4, max_length=8)
    new_password: str = Field(..., min_length=8, max_length=128)


# ---------------------------------------------------------------------------
# User / profile responses
# ---------------------------------------------------------------------------
class UserRead(CamelModel):
    id: uuid.UUID
    role: UserRole
    full_name: str
    business_name: Optional[str] = None
    phone_number: Optional[str] = None
    email: Optional[str] = None
    county: Optional[str] = None
    account_type: AccountType
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime


class ManufacturerProfile(CamelModel):
    user_id: uuid.UUID
    business_type: Optional[BusinessType] = None
    county: Optional[str] = None
    trust_score_id: uuid.UUID
    preferred_supplier_ids: list[uuid.UUID] = []


class SupplierProfile(CamelModel):
    user_id: uuid.UUID
    business_name: Optional[str] = None
    county: Optional[str] = None
    verified: bool
    catalog_item_count: int


class AuthResult(CamelModel):
    user: UserRead
    access_token: str
    refresh_token: str
    expires_in: int


class UserUpdate(_PhoneMixin, CamelModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=120)
    business_name: Optional[str] = Field(None, max_length=255)
    phone_number: Optional[str] = None
    email: Optional[EmailStr] = None
    county: Optional[str] = Field(None, max_length=100)
    business_type: Optional[BusinessType] = None
    preferred_supplier_ids: Optional[list[uuid.UUID]] = None


ProfileRead = Union[ManufacturerProfile, SupplierProfile, None]
