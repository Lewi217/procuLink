import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import String, Boolean, DateTime, Enum, Integer, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID, ARRAY

from app.db.base import Base


class UserRole(str, PyEnum):
    MANUFACTURER = "MANUFACTURER"
    SUPPLIER = "SUPPLIER"
    ADMIN = "ADMIN"


class AccountType(str, PyEnum):
    APP = "APP"
    SMS_ONLY = "SMS_ONLY"


class BusinessType(str, PyEnum):
    METAL_FABRICATION = "METAL_FABRICATION"
    CARPENTRY = "CARPENTRY"
    AGRO_PROCESSING = "AGRO_PROCESSING"
    PACKAGING = "PACKAGING"
    OTHER = "OTHER"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Phone is the primary login identifier (E.164, e.g. +254712345678). Email is optional.
    phone_number: Mapped[str | None] = mapped_column(String(20), unique=True, index=True, nullable=True)
    email: Mapped[str | None] = mapped_column(String, unique=True, index=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String, nullable=False)
    business_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    county: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    # Null for SMS_ONLY accounts that never set an app password
    password_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role_enum", create_type=False),
        nullable=False,
        default=UserRole.MANUFACTURER,
    )
    account_type: Mapped[AccountType] = mapped_column(
        Enum(AccountType, name="account_type_enum", create_type=False),
        nullable=False,
        default=AccountType.APP,
    )
    business_type: Mapped[BusinessType | None] = mapped_column(
        Enum(BusinessType, name="business_type_enum", create_type=False), nullable=True
    )
    preferred_supplier_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=False, default=list, server_default="{}"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    failed_login_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
