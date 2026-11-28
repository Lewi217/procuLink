import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db_dep, require_supplier
from app.models.user import User
from app.schemas.catalog import CatalogItemCreate, CatalogItemUpdate
from app.services import catalog_service
from app.utils.responses import ok, paginated

router = APIRouter()


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_catalog_item(
    data: CatalogItemCreate, db: AsyncSession = Depends(get_db_dep), current_user: User = Depends(require_supplier),
):
    """Create a catalog item. Requires SUPPLIER."""
    return ok(await catalog_service.create_item(db, current_user, data), message="Catalog item created.")


@router.get("")
async def list_catalog_items(
    search: Optional[str] = None,
    category: Optional[str] = None,
    county: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    db: AsyncSession = Depends(get_db_dep),
):
    """Public browse/search."""
    items, total = await catalog_service.list_items(db, search, category, county, page, page_size)
    return paginated(items, total, page, page_size)


@router.get("/supplier/{supplier_id}")
async def get_supplier_catalog(
    supplier_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100, alias="pageSize"),
    db: AsyncSession = Depends(get_db_dep),
):
    items, total = await catalog_service.list_items(db, None, None, None, page, page_size, supplier_id=supplier_id)
    return paginated(items, total, page, page_size)


@router.get("/{item_id}")
async def get_catalog_item(item_id: uuid.UUID, db: AsyncSession = Depends(get_db_dep)):
    item = await catalog_service.get_item(db, item_id)
    return ok(await catalog_service.read_one(db, item))


@router.put("/{item_id}")
async def update_catalog_item(
    item_id: uuid.UUID, data: CatalogItemUpdate,
    db: AsyncSession = Depends(get_db_dep), current_user: User = Depends(require_supplier),
):
    return ok(await catalog_service.update_item(db, item_id, current_user, data), message="Catalog item updated.")


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_catalog_item(
    item_id: uuid.UUID, db: AsyncSession = Depends(get_db_dep), current_user: User = Depends(require_supplier),
):
    await catalog_service.delete_item(db, item_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
