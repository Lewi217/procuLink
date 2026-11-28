from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db_dep as get_db, get_current_user, require_admin, require_manufacturer
from app.models.user import User
from app.schemas.pool import PoolJoinRequest
from app.services import pool_service
from app.utils.responses import ok, paginated

router = APIRouter(prefix="/pools", tags=["Pools"])


@router.get("")
async def list_pools(
    catalog_item_id: Optional[str] = Query(None, alias="catalogItemId"),
    supplier_id: Optional[str] = Query(None, alias="supplierId"),
    status: Optional[str] = Query(None, description="OPEN | LOCKED | EXPIRED | FULFILLED"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    pools, total = await pool_service.list_pools(db, catalog_item_id, supplier_id, status, page, page_size)
    return paginated(pools, total, page, page_size)


@router.get("/{pool_id}/progress")
async def get_pool_progress(pool_id: str, db: AsyncSession = Depends(get_db), _: User = Depends(get_current_user)):
    return ok(await pool_service.get_progress(db, pool_id))


@router.get("/{pool_id}")
async def get_pool(pool_id: str, db: AsyncSession = Depends(get_db), _: User = Depends(get_current_user)):
    pool = await pool_service.get_pool(db, pool_id)
    return ok((await pool_service.enrich(db, [pool]))[0])


@router.post("/{pool_id}/join")
async def join_pool(pool_id: str, body: PoolJoinRequest, db: AsyncSession = Depends(get_db),
                    current_user: User = Depends(require_manufacturer)):
    """Internal — RFQ submission joins pools automatically. Attaches an un-pooled RFQ to this pool."""
    pool = await pool_service.join_pool(db, pool_id, body.rfq_id, current_user)
    return ok((await pool_service.enrich(db, [pool]))[0])


@router.post("/{pool_id}/lock")
async def lock_pool(pool_id: str, db: AsyncSession = Depends(get_db), _: User = Depends(require_admin)):
    """Admin: lock a pool now. Creates the Order and one OrderContribution per RFQ."""
    pool, order = await pool_service.lock_pool(db, pool_id)
    return ok({"pool": (await pool_service.enrich(db, [pool]))[0], "orderId": order.id})
