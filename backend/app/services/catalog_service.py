import uuid
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import CatalogItem
from app.models.user import User, UserRole
from app.repositories import catalog_repository, user_repository
from app.schemas.catalog import CatalogItemCreate, CatalogItemUpdate, CatalogItemRead
from app.utils.exceptions import NotFoundError, ForbiddenError, ValidationError


def to_read(item: CatalogItem, supplier: User | None) -> CatalogItemRead:
    read = CatalogItemRead.model_validate(item)
    if supplier:
        read.supplier_name = supplier.business_name or supplier.full_name
        read.supplier_county = supplier.county
    return read


async def read_one(db: AsyncSession, item: CatalogItem) -> CatalogItemRead:
    return to_read(item, await user_repository.get_by_id(db, item.supplier_id))


async def create_item(db: AsyncSession, supplier: User, data: CatalogItemCreate) -> CatalogItemRead:
    item = await catalog_repository.create(db, supplier.id, data.model_dump())
    await db.commit()
    return to_read(item, supplier)


async def get_item(db: AsyncSession, item_id: uuid.UUID) -> CatalogItem:
    item = await catalog_repository.get_by_id(db, item_id)
    if not item:
        raise NotFoundError(message="Catalog item not found.")
    return item


async def list_items(db: AsyncSession, search, category, county, page, page_size, supplier_id=None):
    rows, total = await catalog_repository.get_list(db, search, category, county, supplier_id, page, page_size)
    return [to_read(i, s) for i, s in rows], total


async def update_item(db: AsyncSession, item_id: uuid.UUID, current_user: User, data: CatalogItemUpdate) -> CatalogItemRead:
    item = await get_item(db, item_id)
    _assert_owner(item, current_user)
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    retail = changes.get("retail_price_per_unit", item.retail_price_per_unit)
    bulk = changes.get("bulk_price_per_unit", item.bulk_price_per_unit)
    if bulk > retail:
        raise ValidationError(
            message="Bulk price cannot be higher than retail price.",
            fields={"bulkPricePerUnit": "Must be ≤ retailPricePerUnit"},
        )
    item = await catalog_repository.update(db, item, changes)
    await db.commit()
    return await read_one(db, item)


async def delete_item(db: AsyncSession, item_id: uuid.UUID, current_user: User) -> None:
    item = await get_item(db, item_id)
    _assert_owner(item, current_user)
    await catalog_repository.soft_delete(db, item)
    await db.commit()


def _assert_owner(item: CatalogItem, current_user: User) -> None:
    if current_user.role == UserRole.ADMIN:
        return
    if item.supplier_id != current_user.id:
        raise ForbiddenError(message="You can only modify your own catalog items.")
