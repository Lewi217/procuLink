import hmac
import jwt
from fastapi import Depends, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.utils.exceptions import UnauthorizedError, ForbiddenError

_bearer_scheme = HTTPBearer(auto_error=False)


# One callable for every dependency so FastAPI caches it: a request gets exactly one
# session, shared by the route and get_current_user.
get_session = get_db
get_db_dep = get_db


def _extract_user_id(credentials: HTTPAuthorizationCredentials | None) -> str:
    if credentials is None:
        raise UnauthorizedError(message="Not authenticated — missing Bearer token.")
    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError(message="Access token has expired.")
    except jwt.PyJWTError:
        raise UnauthorizedError(message="Could not validate credentials.")

    if payload.get("type") == "refresh":
        raise UnauthorizedError(message="Cannot use a refresh token as an access token.")
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError(message="Invalid token payload.")
    return user_id


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    user = await user_repository.get_by_id(db, _extract_user_id(credentials))
    if not user:
        raise UnauthorizedError(message="User not found.")
    if not user.is_active:
        raise ForbiddenError(message="This account has been suspended.")
    return user


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    if credentials is None:
        return None
    return await get_current_user(credentials, db)


def require_roles(*roles: UserRole):
    async def _check_role(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise ForbiddenError(message=f"Access denied — required role(s): {[r.value for r in roles]}")
        return current_user
    return _check_role


require_admin = require_roles(UserRole.ADMIN)
require_manufacturer = require_roles(UserRole.MANUFACTURER, UserRole.ADMIN)
require_supplier = require_roles(UserRole.SUPPLIER, UserRole.ADMIN)


async def require_internal_or_admin(
    x_internal_key: str | None = Header(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> None:
    """For endpoints called by the USSD gateway / schedulers: shared X-Internal-Key, or an admin JWT."""
    if x_internal_key and settings.INTERNAL_API_KEY and hmac.compare_digest(x_internal_key, settings.INTERNAL_API_KEY):
        return
    user = await get_current_user(credentials, db)
    if user.role != UserRole.ADMIN:
        raise ForbiddenError(message="Internal endpoint.")
