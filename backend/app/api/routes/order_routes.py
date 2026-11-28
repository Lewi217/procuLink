from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db_dep as get_db, get_current_user, require_supplier, require_manufacturer
from app.models.user import User
from app.schemas.order import OrderStatusUpdate
from app.services import order_service
from app.utils.responses import ok, paginated

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.get("/mine")
async def my_orders(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manufacturer),
):
    """Manufacturer view — orders they contributed to, with `myContribution`."""
    orders, total = await order_service.list_mine(db, current_user, status, page, page_size)
    return paginated(orders, total, page, page_size)


@router.get("/supplier")
async def supplier_orders(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_supplier),
):
    orders, total = await order_service.list_supplier(db, current_user, status, page, page_size)
    return paginated(orders, total, page, page_size)


@router.get("/{order_id}")
async def get_order(order_id: str, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return ok(await order_service.get_order(db, order_id, current_user))


@router.put("/{order_id}/status")
async def update_order_status(order_id: str, body: OrderStatusUpdate, db: AsyncSession = Depends(get_db),
                              current_user: User = Depends(require_supplier)):
    """Supplier: PAID→FULFILLED→DELIVERED, or cancel. Admin may also mark AWAITING_PAYMENT→PAID (override)."""
    return ok(await order_service.update_status(db, order_id, current_user, body.status))


@router.post("/{order_id}/contributions/{contribution_id}/confirm-delivery")
async def confirm_delivery(order_id: str, contribution_id: str, db: AsyncSession = Depends(get_db),
                           current_user: User = Depends(require_manufacturer)):
    """Manufacturer confirms they received their share. Feeds the trust score."""
    return ok(await order_service.confirm_delivery(db, order_id, contribution_id, current_user))
