import logging

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db_dep as get_db, require_internal_or_admin
from app.core.config import settings
from app.models.user import User
from app.schemas.user import (
    RegisterRequest, RegisterSmsOnlyRequest, LoginRequest, RefreshRequest, LogoutRequest,
    ForgotPasswordRequest, ResetPasswordRequest, UserRead,
)
from app.services import user_service
from app.utils.responses import ok

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Create an APP account (MANUFACTURER or SUPPLIER). Returns the user plus access/refresh tokens."""
    return ok(await user_service.register_user(db, body), message="Account created successfully.")


@router.post("/login")
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Log in with phoneNumber (or email) + password. Locks the account after repeated failures (423)."""
    return ok(await user_service.login_user(db, body), message="Logged in successfully.")


@router.post("/refresh")
async def refresh(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    return ok(await user_service.refresh_access_token(db, body.refresh_token))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    body: LogoutRequest | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Revokes the given refresh token. The client should discard both tokens."""
    await user_service.logout(db, current_user, body.refresh_token if body else None)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/register-sms-only", status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_internal_or_admin)])
async def register_sms_only(body: RegisterSmsOnlyRequest, db: AsyncSession = Depends(get_db)):
    """Internal — called by the USSD gateway (X-Internal-Key) or an admin."""
    user = await user_service.register_sms_only(db, body)
    return ok({"user": UserRead.model_validate(user)})


@router.post("/forgot-password")
async def forgot_password(body: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    """Issue a password-reset OTP. Always returns 200 so phone numbers can't be enumerated."""
    otp = await user_service.forgot_password(db, body.phone_number)
    meta = {}
    if otp and settings.is_development:
        # SMS delivery is part of the (not yet built) notifications module. In development,
        # surface the code so the reset flow can be exercised end to end.
        meta["devOtp"] = otp
        logger.info("Password reset OTP for %s: %s", body.phone_number, otp)
    return ok({"sent": True, "expiresInMinutes": settings.OTP_EXPIRE_MINUTES}, meta=meta,
              message="If that number is registered, a reset code has been sent.")


@router.post("/reset-password")
async def reset_password(body: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    await user_service.reset_password(db, body.phone_number, body.otp, body.new_password)
    return ok({"reset": True}, message="Password updated. You can now log in.")


@router.get("/me", include_in_schema=False)
async def get_me_legacy(current_user: User = Depends(get_current_user)):
    """Legacy alias — prefer GET /users/me."""
    return ok(UserRead.model_validate(current_user))
