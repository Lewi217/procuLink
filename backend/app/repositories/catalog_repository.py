import uuid
from typing import Optional

from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import CatalogItem
from app.models.user import User


async def create(db: AsyncSession, supplier_id: uuid.UUID, data: dict) -> CatalogItem:
    item = CatalogItem(supplier_id=supplier_id, **data)
    db.add(item)
    await db.flush()
    await db.refresh(item)
    return item


async def get_by_id(db: AsyncSession, item_id: uuid.UUID | str, for_update: bool = False) -> CatalogItem | None:
    stmt = select(CatalogItem).where(CatalogItem.id == item_id, CatalogItem.is_active == True)  # noqa: E712
    if for_update:
        stmt = stmt.with_for_update()
    return (await db.execute(stmt)).scalars().first()


async def lock_items(db: AsyncSession, *item_ids) -> None:
    """
    Serialise pool changes per catalog item. Every pool-mutating path takes this lock FIRST
    (lock order: catalog item → rfq → pool). FOR NO KEY UPDATE does not conflict with the
    KEY SHARE locks that inserting an RFQ (FK) takes, so it cannot deadlock against them.
    """
    ids = sorted({i for i in item_ids if i}, key=str)
    if ids:
        await db.execute(
            select(CatalogItem.id).where(CatalogItem.id.in_(ids)).order_by(CatalogItem.id).with_for_update(key_share=True)  # → FOR NO KEY UPDATE
        )


async def get_many(db: AsyncSession, ids: set) -> dict:
    """Includes inactive items (used to label historic pools/orders)."""
    if not ids:
        return {}
    rows = (await db.execute(select(CatalogItem).where(CatalogItem.id.in_(ids)))).scalars().all()
    return {i.id: i for i in rows}


async def get_list(
    db: AsyncSession,
    search: Optional[str] = None,
    category: Optional[str] = None,
    county: Optional[str] = None,
    supplier_id: Optional[uuid.UUID | str] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[tuple[CatalogItem, User]], int]:
    stmt = (
        select(CatalogItem, User)
        .join(User, User.id == CatalogItem.supplier_id)
        .where(CatalogItem.is_active == True, User.is_active == True)  # noqa: E712
    )
    if search:
        terms = [t for t in search.split() if t]
        for t in terms:
            stmt = stmt.where(or_(CatalogItem.name.ilike(f"%{t}%"), User.business_name.ilike(f"%{t}%")))
    if category:
        stmt = stmt.where(CatalogItem.category == category.upper())
    if county:
        stmt = stmt.where(func.lower(User.county) == county.lower())
    if supplier_id:
        stmt = stmt.where(CatalogItem.supplier_id == supplier_id)

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    stmt = stmt.order_by(CatalogItem.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    return [(row[0], row[1]) for row in (await db.execute(stmt)).all()], total


async def update(db: AsyncSession, item: CatalogItem, data: dict) -> CatalogItem:
    for field, value in data.items():
        if value is not None:
            setattr(item, field, value)
    await db.flush()
    await db.refresh(item)
    return item


async def soft_delete(db: AsyncSession, item: CatalogItem) -> None:
    item.is_active = False
    await db.flush()
