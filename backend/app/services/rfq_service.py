import uuid
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.rfq import RFQ, RFQStatus
from app.models.user import User, UserRole
from app.repositories import rfq_repository, catalog_repository
from app.schemas.rfq import RFQCreate, RFQUpdate
from app.services import pool_service
from app.utils.exceptions import NotFoundError, ForbiddenError, PoolAlreadyLockedError

EDITABLE = (RFQStatus.PARSED, RFQStatus.POOLING)


async def parse_rfq(db: AsyncSession, raw_text: str) -> dict:
    """NLP parse — no DB writes."""
    from app.services.ai_parser import parse
    return await parse(db, raw_text)


async def submit_rfq(db: AsyncSession, manufacturer: User, data: RFQCreate) -> RFQ:
    """
    1. Idempotency on clientGeneratedId
    2. Validate catalog item
    3. Create RFQ, attach to the open pool for that item (or create one)
    4. Pool auto-locks (creating the Order) if the threshold is reached
    """
    if data.client_generated_id:
        existing = await rfq_repository.get_by_client_id(db, data.client_generated_id)
        if existing:
            if existing.manufacturer_id != manufacturer.id:
                raise ForbiddenError("clientGeneratedId already used.")
            return existing

    await catalog_repository.lock_items(db, data.matched_catalog_item_id)
    item = await catalog_repository.get_by_id(db, data.matched_catalog_item_id)
    if not item:
        raise NotFoundError("Catalog item not found or inactive.")

    rfq = await rfq_repository.create(db, {
        "manufacturer_id": manufacturer.id,
        "catalog_item_id": item.id,
        "raw_text": data.raw_text,
        "input_channel": data.input_channel,
        "parsed_material": item.name,
        "parsed_quantity": data.quantity,
        # Pools are counted in the catalog item's unit, so the RFQ uses it too
        "parsed_unit": item.unit.value,
        "parsed_notes": data.notes,
        "parse_confidence": data.parse_confidence,
        "status": RFQStatus.PARSED,
        "client_generated_id": data.client_generated_id,
    })

    pool = await pool_service.find_or_create_open_pool(db, item)
    await pool_service.attach_rfq(db, rfq, pool)
    await db.commit()
    await db.refresh(rfq)
    return rfq


async def get_rfq(db: AsyncSession, rfq_id, current_user: User, for_update: bool = False) -> RFQ:
    try:
        rid = uuid.UUID(str(rfq_id))
    except ValueError:
        raise NotFoundError("RFQ not found.")
    rfq = await rfq_repository.get_by_id(db, rid, for_update=for_update)
    if not rfq:
        raise NotFoundError("RFQ not found.")
    if rfq.manufacturer_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ForbiddenError("You do not have access to this RFQ.")
    return rfq


async def list_mine(db, manufacturer: User, status: Optional[str], page: int, page_size: int):
    return await rfq_repository.get_mine(db, manufacturer.id, status, page, page_size)


async def update_rfq(db: AsyncSession, rfq_id, current_user: User, data: RFQUpdate) -> RFQ:
    current = await get_rfq(db, rfq_id, current_user)
    await catalog_repository.lock_items(db, current.catalog_item_id, data.matched_catalog_item_id)
    rfq = await get_rfq(db, rfq_id, current_user, for_update=True)
    if rfq.status not in EDITABLE:
        raise PoolAlreadyLockedError("This RFQ's pool has locked; it can no longer be edited.")

    changes = data.model_dump(exclude_unset=True)
    new_item_id = changes.get("matched_catalog_item_id")
    new_qty = changes.get("quantity")
    if "notes" in changes:
        rfq.parsed_notes = changes["notes"]

    item_changed = new_item_id and new_item_id != rfq.catalog_item_id
    qty_changed = new_qty and new_qty != rfq.parsed_quantity

    if item_changed or qty_changed:
        new_item = None
        if item_changed:
            new_item = await catalog_repository.get_by_id(db, new_item_id)
            if not new_item:
                raise NotFoundError("Catalog item not found or inactive.")
        # Take the RFQ out of its current pool, apply changes, then re-pool
        if rfq.status == RFQStatus.POOLING:
            await pool_service.detach_rfq(db, rfq)
        if new_item:
            rfq.catalog_item_id = new_item.id
            rfq.parsed_material = new_item.name
            rfq.parsed_unit = new_item.unit.value
            rfq.pool_id = None
        if qty_changed:
            rfq.parsed_quantity = new_qty
        await db.flush()

        item = new_item or await catalog_repository.get_by_id(db, rfq.catalog_item_id)
        if not item:
            raise NotFoundError("Catalog item is no longer available.")
        pool = await pool_service.find_or_create_open_pool(db, item)
        await pool_service.attach_rfq(db, rfq, pool)

    await db.commit()
    await db.refresh(rfq)
    return rfq


async def cancel_rfq(db: AsyncSession, rfq_id, current_user: User) -> None:
    current = await get_rfq(db, rfq_id, current_user)
    await catalog_repository.lock_items(db, current.catalog_item_id)
    rfq = await get_rfq(db, rfq_id, current_user, for_update=True)
    if rfq.status == RFQStatus.CANCELLED:
        return
    if rfq.status not in EDITABLE:
        raise PoolAlreadyLockedError("This RFQ's pool has locked; it can no longer be cancelled.")
    if rfq.status == RFQStatus.POOLING:
        await pool_service.detach_rfq(db, rfq)
    rfq.status = RFQStatus.CANCELLED
    await db.commit()
