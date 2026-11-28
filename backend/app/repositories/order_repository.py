import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import Order, OrderContribution, OrderStatus


async def get_by_id(db: AsyncSession, order_id: uuid.UUID | str, for_update: bool = False) -> Order | None:
    stmt = select(Order).where(Order.id == order_id)
    if for_update:
        stmt = stmt.with_for_update()
    return (await db.execute(stmt)).scalars().first()


async def get_by_pool(db: AsyncSession, pool_id: uuid.UUID) -> Order | None:
    return (await db.execute(select(Order).where(Order.pool_id == pool_id))).scalars().first()


async def contributions_for(db: AsyncSession, order_ids: list[uuid.UUID]) -> dict:
    if not order_ids:
        return {}
    rows = (await db.execute(
        select(OrderContribution).where(OrderContribution.order_id.in_(order_ids))
        .order_by(OrderContribution.created_at)
    )).scalars().all()
    out: dict = {}
    for c in rows:
        out.setdefault(c.order_id, []).append(c)
    return out


async def get_contribution(db: AsyncSession, contribution_id: uuid.UUID | str) -> OrderContribution | None:
    return (await db.execute(select(OrderContribution).where(OrderContribution.id == contribution_id))).scalars().first()


async def _paged(db, stmt, page, page_size):
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    stmt = stmt.order_by(Order.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    return list((await db.execute(stmt)).scalars().all()), total


def _status_filter(stmt, status: Optional[str]):
    if status:
        statuses = [s.strip().upper() for s in status.split(",") if s.strip()]
        stmt = stmt.where(Order.status.in_(statuses))
    return stmt


async def list_for_manufacturer(db, manufacturer_id, status=None, page=1, page_size=20):
    stmt = select(Order).where(
        Order.id.in_(select(OrderContribution.order_id).where(OrderContribution.manufacturer_id == manufacturer_id))
    )
    return await _paged(db, _status_filter(stmt, status), page, page_size)


async def list_for_supplier(db, supplier_id, status=None, page=1, page_size=20):
    return await _paged(db, _status_filter(select(Order).where(Order.supplier_id == supplier_id), status), page, page_size)


async def list_all(db, status=None, page=1, page_size=20):
    return await _paged(db, _status_filter(select(Order), status), page, page_size)


async def month_stats(db: AsyncSession, since: datetime) -> tuple[int, float]:
    row = (await db.execute(
        select(func.count(Order.id), func.coalesce(func.sum(Order.total_amount), 0))
        .where(Order.created_at >= since, Order.status != OrderStatus.CANCELLED)
    )).one()
    return int(row[0]), float(row[1])
