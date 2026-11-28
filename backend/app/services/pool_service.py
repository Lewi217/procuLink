import logging
import uuid
from decimal import Decimal
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import CatalogItem
from app.models.order import Order, OrderContribution, OrderStatus
from app.models.pool import Pool, PoolStatus
from app.models.rfq import RFQ, RFQStatus
from app.repositories import pool_repository, rfq_repository, catalog_repository, user_repository, order_repository
from app.schemas.pool import PoolRead, PoolProgress
from app.utils.exceptions import NotFoundError, PoolAlreadyLockedError, ValidationError, ForbiddenError

logger = logging.getLogger(__name__)


def _parse_uuid(value: str | uuid.UUID, label: str = "id") -> uuid.UUID:
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        raise NotFoundError(f"{label} not found.")


def _pct(total: int, threshold: int) -> int:
    return min(100, round(total / threshold * 100)) if threshold else 0


async def enrich(db: AsyncSession, pools: list[Pool]) -> list[PoolRead]:
    items = await catalog_repository.get_many(db, {p.catalog_item_id for p in pools})
    suppliers = await user_repository.get_many(db, {p.supplier_id for p in pools})
    counts = await pool_repository.contributing_counts(db, [p.id for p in pools])
    out = []
    for p in pools:
        read = PoolRead.model_validate(p)
        item, sup = items.get(p.catalog_item_id), suppliers.get(p.supplier_id)
        if item:
            read.catalog_item_name = item.name
            read.unit = item.unit.value
            read.bulk_price_per_unit = float(item.bulk_price_per_unit)
            read.retail_price_per_unit = float(item.retail_price_per_unit)
        if sup:
            read.supplier_name = sup.business_name or sup.full_name
        read.percent_complete = _pct(p.total_quantity, p.threshold_quantity)
        read.contributing_manufacturer_count = counts.get(p.id, 0)
        out.append(read)
    return out


async def get_pool(db: AsyncSession, pool_id, for_update: bool = False) -> Pool:
    pool = await pool_repository.get_by_id(db, _parse_uuid(pool_id, "Pool"), for_update=for_update)
    if not pool:
        raise NotFoundError("Pool not found.")
    return pool


async def list_pools(db, catalog_item_id, supplier_id, status, page, page_size, pool_ids=None):
    pools, total = await pool_repository.get_list(
        db,
        catalog_item_id=_parse_uuid(catalog_item_id, "Catalog item") if catalog_item_id else None,
        supplier_id=_parse_uuid(supplier_id, "Supplier") if supplier_id else None,
        status=status, pool_ids=pool_ids, page=page, page_size=page_size,
    )
    return await enrich(db, pools), total


async def get_progress(db: AsyncSession, pool_id) -> PoolProgress:
    pool = await get_pool(db, pool_id)
    counts = await pool_repository.contributing_counts(db, [pool.id])
    return PoolProgress(
        pool_id=pool.id,
        total_quantity=pool.total_quantity,
        threshold_quantity=pool.threshold_quantity,
        percent_complete=_pct(pool.total_quantity, pool.threshold_quantity),
        contributing_manufacturer_count=counts.get(pool.id, 0),
    )


# ---------------------------------------------------------------------------
# Joining
# ---------------------------------------------------------------------------
async def find_or_create_open_pool(db: AsyncSession, item: CatalogItem) -> Pool:
    """Caller must already hold catalog_repository.lock_items(item.id)."""
    pool = await pool_repository.get_open_for_item(db, item.id, for_update=True)
    if pool:
        return pool
    return await pool_repository.create(db, item.id, item.supplier_id, item.bulk_threshold_quantity)


async def attach_rfq(db: AsyncSession, rfq: RFQ, pool: Pool) -> Optional[Order]:
    """Add an RFQ's quantity to an OPEN pool. Locks the pool (and returns the new Order) if the threshold is met."""
    if pool.status != PoolStatus.OPEN:
        raise PoolAlreadyLockedError()
    await pool_repository.add_quantity(db, pool, rfq.parsed_quantity or 0)
    rfq.pool_id = pool.id
    rfq.status = RFQStatus.POOLING
    await db.flush()
    if pool.total_quantity >= pool.threshold_quantity:
        return await lock(db, pool)
    return None


async def detach_rfq(db: AsyncSession, rfq: RFQ) -> None:
    """Remove an RFQ's quantity from its (OPEN) pool."""
    if not rfq.pool_id:
        return
    pool = await pool_repository.get_by_id(db, rfq.pool_id, for_update=True)
    if pool and pool.status == PoolStatus.OPEN:
        await pool_repository.add_quantity(db, pool, -(rfq.parsed_quantity or 0))


async def join_pool(db: AsyncSession, pool_id, rfq_id: uuid.UUID, current_user) -> Pool:
    """POST /pools/{id}/join — attach an un-pooled (PARSED) RFQ to a specific open pool."""
    await catalog_repository.lock_items(db, (await get_pool(db, pool_id)).catalog_item_id)
    pool = await get_pool(db, pool_id, for_update=True)
    rfq = await rfq_repository.get_by_id(db, rfq_id, for_update=True)
    if not rfq:
        raise NotFoundError("RFQ not found.")
    if rfq.manufacturer_id != current_user.id and current_user.role.value != "ADMIN":
        raise ForbiddenError("You do not have access to this RFQ.")
    if rfq.status != RFQStatus.PARSED or rfq.pool_id:
        raise ValidationError("RFQ is already in a pool.")
    if rfq.catalog_item_id != pool.catalog_item_id:
        raise ValidationError("RFQ is for a different catalog item than this pool.")
    await attach_rfq(db, rfq, pool)
    await db.commit()
    await db.refresh(pool)
    return pool


# ---------------------------------------------------------------------------
# Locking → Order + OrderContributions
# ---------------------------------------------------------------------------
async def lock(db: AsyncSession, pool: Pool) -> Order:
    """
    Lock a pool: mark it LOCKED, lock its RFQs, and create one Order plus one
    OrderContribution per RFQ, priced at the catalog item's bulk rate.
    Caller is responsible for committing.
    """
    if pool.status != PoolStatus.OPEN:
        raise PoolAlreadyLockedError()

    rfqs = [r for r in await rfq_repository.active_in_pool(db, pool.id) if r.status == RFQStatus.POOLING]
    if not rfqs:
        raise ValidationError("Cannot lock an empty pool.")

    item = (await catalog_repository.get_many(db, {pool.catalog_item_id})).get(pool.catalog_item_id)
    unit_price = Decimal(item.bulk_price_per_unit) if item else Decimal(0)

    await pool_repository.mark_locked(db, pool)
    await rfq_repository.set_status_in_pool(db, pool.id, [RFQStatus.POOLING], RFQStatus.LOCKED)

    total_qty = sum(r.parsed_quantity or 0 for r in rfqs)
    order = Order(
        pool_id=pool.id, supplier_id=pool.supplier_id,
        total_amount=unit_price * total_qty, status=OrderStatus.AWAITING_PAYMENT,
    )
    db.add(order)
    await db.flush()
    for r in rfqs:
        db.add(OrderContribution(
            order_id=order.id, manufacturer_id=r.manufacturer_id, rfq_id=r.id,
            quantity=r.parsed_quantity or 0, amount_due=unit_price * (r.parsed_quantity or 0),
        ))
    await db.flush()
    # TODO(notifications): send POOL_LOCKED to every contributing manufacturer.
    logger.info("Pool %s locked → order %s (%d contributions)", pool.id, order.id, len(rfqs))
    return order


async def lock_pool(db: AsyncSession, pool_id) -> tuple[Pool, Order]:
    await catalog_repository.lock_items(db, (await get_pool(db, pool_id)).catalog_item_id)
    pool = await get_pool(db, pool_id, for_update=True)
    order = await lock(db, pool)
    await db.commit()
    await db.refresh(pool)
    return pool, order


async def sweep_lockable_pools(db: AsyncSession) -> int:
    """Scheduled job: lock any OPEN pool whose quantity has reached its threshold."""
    locked = 0
    for pid in await pool_repository.lockable_pool_ids(db):
        candidate = await pool_repository.get_by_id(db, pid)
        await catalog_repository.lock_items(db, candidate.catalog_item_id)
        pool = await pool_repository.get_by_id(db, pid, for_update=True)
        if pool and pool.status == PoolStatus.OPEN and pool.total_quantity >= pool.threshold_quantity:
            try:
                await lock(db, pool)
                await db.commit()
                locked += 1
            except ValidationError:
                await db.rollback()
    return locked
