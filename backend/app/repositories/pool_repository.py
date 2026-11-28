import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.pool import Pool, PoolStatus
from app.models.rfq import RFQ, RFQStatus


async def get_open_for_item(db: AsyncSession, catalog_item_id: uuid.UUID, for_update: bool = False) -> Pool | None:
    stmt = select(Pool).where(Pool.catalog_item_id == catalog_item_id, Pool.status == PoolStatus.OPEN)
    if for_update:
        stmt = stmt.with_for_update()
    return (await db.execute(stmt)).scalars().first()


async def create(db: AsyncSession, catalog_item_id: uuid.UUID, supplier_id: uuid.UUID, threshold_quantity: int) -> Pool:
    pool = Pool(
        catalog_item_id=catalog_item_id, supplier_id=supplier_id,
        threshold_quantity=threshold_quantity, total_quantity=0, status=PoolStatus.OPEN,
    )
    db.add(pool)
    await db.flush()
    await db.refresh(pool)
    return pool


async def add_quantity(db: AsyncSession, pool: Pool, qty: int) -> Pool:
    pool.total_quantity = max(0, pool.total_quantity + qty)
    await db.flush()
    return pool


async def mark_locked(db: AsyncSession, pool: Pool) -> Pool:
    pool.status = PoolStatus.LOCKED
    pool.locked_at = datetime.now(timezone.utc)
    await db.flush()
    return pool


async def get_by_id(db: AsyncSession, pool_id: uuid.UUID | str, for_update: bool = False) -> Pool | None:
    stmt = select(Pool).where(Pool.id == pool_id)
    if for_update:
        stmt = stmt.with_for_update()
    return (await db.execute(stmt)).scalars().first()


async def get_list(
    db: AsyncSession,
    catalog_item_id: Optional[uuid.UUID] = None,
    supplier_id: Optional[uuid.UUID] = None,
    status: Optional[str] = None,
    pool_ids: Optional[set] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Pool], int]:
    stmt = select(Pool)
    if catalog_item_id:
        stmt = stmt.where(Pool.catalog_item_id == catalog_item_id)
    if supplier_id:
        stmt = stmt.where(Pool.supplier_id == supplier_id)
    if status:
        stmt = stmt.where(Pool.status == status.upper())
    if pool_ids is not None:
        stmt = stmt.where(Pool.id.in_(pool_ids))

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    stmt = stmt.order_by(Pool.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    return list((await db.execute(stmt)).scalars().all()), total


async def contributing_counts(db: AsyncSession, pool_ids: list[uuid.UUID]) -> dict:
    if not pool_ids:
        return {}
    stmt = (
        select(RFQ.pool_id, func.count(func.distinct(RFQ.manufacturer_id)))
        .where(RFQ.pool_id.in_(pool_ids), RFQ.status != RFQStatus.CANCELLED)
        .group_by(RFQ.pool_id)
    )
    return {pid: n for pid, n in (await db.execute(stmt)).all()}


async def lockable_pool_ids(db: AsyncSession) -> list[uuid.UUID]:
    stmt = select(Pool.id).where(
        Pool.status == PoolStatus.OPEN,
        Pool.total_quantity > 0,
        Pool.total_quantity >= Pool.threshold_quantity,
    )
    return list((await db.execute(stmt)).scalars().all())
