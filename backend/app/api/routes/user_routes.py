import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db_dep as get_db, require_admin
from app.models.user import User
from app.repositories import user_repository
from app.schemas.user import UserRead, UserUpdate
from app.services import user_service
from app.utils.responses import ok, paginated

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me")
async def get_me(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Current user + role profile (ManufacturerProfile or SupplierProfile)."""
    return ok({
        "user": UserRead.model_validate(current_user),
        "profile": await user_service.build_profile(db, current_user),
    })


@router.put("/me")
async def update_me(body: UserUpdate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    user = await user_service.update_me(db, current_user, body)
    return ok({"user": UserRead.model_validate(user), "profile": await user_service.build_profile(db, user)})


@router.get("")
async def list_users(
    role: Optional[str] = None,
    county: Optional[str] = None,
    status: Optional[str] = Query(None, description="ACTIVE | SUSPENDED"),
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    users, total = await user_repository.get_users_list(db, role, status, county, search, page, page_size)
    return paginated([UserRead.model_validate(u) for u in users], total, page, page_size)


@router.get("/{user_id}")
async def get_user(user_id: uuid.UUID, db: AsyncSession = Depends(get_db), _: User = Depends(require_admin)):
    user = await user_service.get_user_or_404(db, user_id)
    return ok({"user": UserRead.model_validate(user), "profile": await user_service.build_profile(db, user)})
