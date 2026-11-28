import logging
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    get_password_hash, verify_password, create_access_token, create_refresh_token,
    decode_token, generate_otp, hash_otp, otp_matches,
)
from app.models.auth_token import RevokedToken, PasswordResetOTP
from app.models.catalog import CatalogItem
from app.models.user import User, UserRole, AccountType
from app.repositories import user_repository
from app.schemas.user import (
    RegisterRequest, RegisterSmsOnlyRequest, LoginRequest, UserUpdate, UserRead, AuthResult,
    ManufacturerProfile, SupplierProfile,
)
from app.utils.exceptions import (
    DuplicateResourceError, InvalidCredentialsError, InvalidRefreshTokenError, RefreshTokenExpiredError,
    PhoneAlreadyRegisteredError, AccountLockedError, InvalidOTPError, OTPExpiredError, ForbiddenError,
    NotFoundError, ValidationError,
)

logger = logging.getLogger(__name__)

MAX_OTP_ATTEMPTS = 5


def _now() -> datetime:
    return datetime.now(timezone.utc)


def issue_tokens(user: User) -> AuthResult:
    return AuthResult(
        user=UserRead.model_validate(user),
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_SECONDS,
    )


async def _ensure_unique(db: AsyncSession, phone: str | None, email: str | None, exclude_id=None) -> None:
    if phone:
        existing = await user_repository.get_by_phone(db, phone)
        if existing and existing.id != exclude_id:
            raise PhoneAlreadyRegisteredError()
    if email:
        existing = await user_repository.get_by_email(db, email)
        if existing and existing.id != exclude_id:
            raise DuplicateResourceError(message="An account with this email address already exists.")


# ---------------------------------------------------------------------------
# Registration / login
# ---------------------------------------------------------------------------
async def register_user(db: AsyncSession, data: RegisterRequest) -> AuthResult:
    await _ensure_unique(db, data.phone_number, data.email)
    user = await user_repository.create(db, {
        "full_name": data.full_name,
        "business_name": data.business_name,
        "phone_number": data.phone_number,
        "email": data.email,
        "role": data.role,
        "county": data.county,
        "business_type": data.business_type if data.role == UserRole.MANUFACTURER else None,
        "account_type": AccountType.APP,
        "password_hash": get_password_hash(data.password),
    })
    await db.commit()
    return issue_tokens(user)


async def register_sms_only(db: AsyncSession, data: RegisterSmsOnlyRequest) -> User:
    await _ensure_unique(db, data.phone_number, None)
    user = await user_repository.create(db, {
        "full_name": data.full_name,
        "phone_number": data.phone_number,
        "role": data.role if data.role != UserRole.ADMIN else UserRole.MANUFACTURER,
        "county": data.county,
        "account_type": AccountType.SMS_ONLY,
        "password_hash": None,
    })
    await db.commit()
    return user


async def login_user(db: AsyncSession, data: LoginRequest) -> AuthResult:
    user = (
        await user_repository.get_by_phone(db, data.phone_number) if data.phone_number
        else await user_repository.get_by_email(db, data.email)
    )
    if not user:
        raise InvalidCredentialsError(message="Incorrect phone number or password.")

    if user.locked_until and user.locked_until > _now():
        raise AccountLockedError()

    if not verify_password(data.password, user.password_hash):
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        if user.failed_login_attempts >= settings.MAX_FAILED_LOGINS:
            user.locked_until = _now() + timedelta(minutes=settings.ACCOUNT_LOCK_MINUTES)
            user.failed_login_attempts = 0
            await db.commit()
            raise AccountLockedError()
        await db.commit()
        raise InvalidCredentialsError(message="Incorrect phone number or password.")

    if not user.is_active:
        raise ForbiddenError(message="This account has been suspended. Contact support.")

    user.failed_login_attempts = 0
    user.locked_until = None
    await db.commit()
    await db.refresh(user)
    return issue_tokens(user)


async def refresh_access_token(db: AsyncSession, refresh_token: str) -> dict:
    try:
        payload = decode_token(refresh_token)
    except jwt.ExpiredSignatureError:
        raise RefreshTokenExpiredError(message="Refresh token has expired. Please log in again.")
    except jwt.PyJWTError:
        raise InvalidRefreshTokenError(message="Invalid refresh token.")

    if payload.get("type") != "refresh" or not payload.get("sub"):
        raise InvalidRefreshTokenError(message="Invalid refresh token.")

    jti = payload.get("jti")
    if jti and await db.get(RevokedToken, jti):
        raise InvalidRefreshTokenError(message="Refresh token has been revoked.")

    user = await user_repository.get_by_id(db, payload["sub"])
    if not user or not user.is_active:
        raise InvalidRefreshTokenError(message="Invalid refresh token.")

    return {"accessToken": create_access_token(user.id), "expiresIn": settings.ACCESS_TOKEN_EXPIRE_SECONDS}


async def logout(db: AsyncSession, user: User, refresh_token: str | None) -> None:
    if not refresh_token:
        return
    try:
        payload = decode_token(refresh_token)
    except jwt.PyJWTError:
        return  # already unusable
    jti = payload.get("jti")
    if payload.get("type") != "refresh" or not jti or payload.get("sub") != str(user.id):
        return
    if not await db.get(RevokedToken, jti):
        db.add(RevokedToken(
            jti=jti, user_id=user.id,
            expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
        ))
        await db.commit()


# ---------------------------------------------------------------------------
# Password reset (OTP)
# ---------------------------------------------------------------------------
async def forgot_password(db: AsyncSession, phone: str) -> str | None:
    """Create a reset OTP. Returns the OTP so the caller can deliver it; returns None for unknown phones."""
    user = await user_repository.get_by_phone(db, phone)
    if not user or not user.is_active:
        return None
    otp = generate_otp()
    existing = await db.get(PasswordResetOTP, user.id)
    if existing:
        await db.delete(existing)
        await db.flush()
    db.add(PasswordResetOTP(
        user_id=user.id, otp_hash=hash_otp(otp), attempts=0,
        expires_at=_now() + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
    ))
    await db.commit()
    # TODO(notifications): deliver the OTP by SMS once the notifications module is built.
    return otp


async def reset_password(db: AsyncSession, phone: str, otp: str, new_password: str) -> None:
    user = await user_repository.get_by_phone(db, phone)
    record = await db.get(PasswordResetOTP, user.id) if user else None
    if not record:
        raise InvalidOTPError()
    if record.expires_at < _now():
        await db.delete(record)
        await db.commit()
        raise OTPExpiredError()
    if record.attempts >= MAX_OTP_ATTEMPTS:
        raise OTPExpiredError(message="Too many attempts. Request a new code.")
    if not otp_matches(otp, record.otp_hash):
        record.attempts += 1
        await db.commit()
        raise InvalidOTPError()

    user.password_hash = get_password_hash(new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    if user.account_type == AccountType.SMS_ONLY:
        user.account_type = AccountType.APP  # they now have an app password
    await db.delete(record)
    await db.commit()


# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------
async def build_profile(db: AsyncSession, user: User):
    if user.role == UserRole.MANUFACTURER:
        return ManufacturerProfile(
            user_id=user.id,
            business_type=user.business_type,
            county=user.county,
            trust_score_id=user.id,
            preferred_supplier_ids=user.preferred_supplier_ids or [],
        )
    if user.role == UserRole.SUPPLIER:
        count = (await db.execute(
            select(func.count()).select_from(CatalogItem)
            .where(CatalogItem.supplier_id == user.id, CatalogItem.is_active == True)  # noqa: E712
        )).scalar() or 0
        return SupplierProfile(
            user_id=user.id,
            business_name=user.business_name,
            county=user.county,
            verified=user.is_verified,
            catalog_item_count=count,
        )
    return None


async def update_me(db: AsyncSession, user: User, data: UserUpdate) -> User:
    changes = data.model_dump(exclude_unset=True)
    for key in ("full_name", "phone_number"):
        if key in changes and changes[key] is None:
            raise ValidationError(message=f"{key} cannot be empty", fields={key: "Required"})
    await _ensure_unique(db, changes.get("phone_number"), changes.get("email"), exclude_id=user.id)

    if "preferred_supplier_ids" in changes and changes["preferred_supplier_ids"]:
        found = await user_repository.get_many(db, set(changes["preferred_supplier_ids"]))
        bad = [str(i) for i in changes["preferred_supplier_ids"]
               if i not in found or found[i].role != UserRole.SUPPLIER]
        if bad:
            raise ValidationError(message="Unknown supplier id(s)", fields={"preferredSupplierIds": ", ".join(bad)})

    for key, value in changes.items():
        setattr(user, key, value)
    await db.commit()
    await db.refresh(user)
    return user


async def get_user_or_404(db: AsyncSession, user_id) -> User:
    user = await user_repository.get_by_id(db, user_id)
    if not user:
        raise NotFoundError(message="User not found.")
    return user
