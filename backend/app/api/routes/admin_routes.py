import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db_dep, require_admin
from app.models.pool import Pool, PoolStatus
from app.models.user import User
from app.repositories import user_repository, order_repository
from app.schemas.admin import UserStatusUpdate, DashboardStats
from app.schemas.user import UserRead
from app.services import pool_service, order_service, user_service
from app.utils.exceptions import NotFoundError, ValidationError
from app.utils.responses import ok, paginated

router = APIRouter()


@router.get("/dashboard/stats")
async def dashboard_stats(db: AsyncSession = Depends(get_db_dep), _: User = Depends(require_admin)):
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    total_users = (await db.execute(select(func.count()).select_from(User))).scalar() or 0
    active_pools = (await db.execute(
        select(func.count()).select_from(Pool).where(Pool.status == PoolStatus.OPEN)
    )).scalar() or 0
    orders, gmv = await order_repository.month_stats(db, month_start)
    return ok(DashboardStats(total_users=total_users, active_pools=active_pools,
                             orders_this_month=orders, gmv_this_month=gmv))


@router.get("/users")
async def list_users(
    role: Optional[str] = None,
    status: Optional[str] = None,
    county: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    db: AsyncSession = Depends(get_db_dep),
    _: User = Depends(require_admin),
):
    users, total = await user_repository.get_users_list(db, role, status, county, search, page, page_size)
    return paginated([UserRead.model_validate(u) for u in users], total, page, page_size)


@router.get("/users/{user_id}")
async def get_user(user_id: uuid.UUID, db: AsyncSession = Depends(get_db_dep), _: User = Depends(require_admin)):
    user = await user_service.get_user_or_404(db, user_id)
    return ok({"user": UserRead.model_validate(user), "profile": await user_service.build_profile(db, user)})


@router.put("/users/{user_id}/status")
async def update_user_status(
    user_id: uuid.UUID, body: UserStatusUpdate,
    db: AsyncSession = Depends(get_db_dep), admin: User = Depends(require_admin),
):
    if user_id == admin.id and body.status == "SUSPENDED":
        raise ValidationError("You cannot suspend your own account.")
    user = await user_repository.update_status(db, user_id, body.status)
    if not user:
        raise NotFoundError(message="User not found")
    await db.commit()
    return ok(UserRead.model_validate(user))


@router.get("/pools")
async def list_pools(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    db: AsyncSession = Depends(get_db_dep),
    _: User = Depends(require_admin),
):
    pools, total = await pool_service.list_pools(db, None, None, status, page, page_size)
    return paginated(pools, total, page, page_size)


@router.get("/orders")
async def list_orders(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    db: AsyncSession = Depends(get_db_dep),
    admin: User = Depends(require_admin),
):
    orders, total = await order_service.list_all(db, admin, status, page, page_size)
    return paginated(orders, total, page, page_size)
