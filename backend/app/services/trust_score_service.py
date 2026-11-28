"""
Trust score = fulfilledOrders / (fulfilledOrders + cancelledOrders) * 100

Manufacturer: fulfilled = contributions whose delivery they confirmed;
              cancelled = contributions on cancelled orders that they had not paid for.
Supplier:     fulfilled = orders that reached DELIVERED; cancelled = orders that were CANCELLED.
"""
import uuid

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import Order, OrderContribution, OrderStatus, ContributionPaymentStatus
from app.models.trust_score import TrustScore
from app.models.user import User, UserRole
from app.schemas.trust_score import TrustScoreRead
from app.utils.exceptions import NotFoundError


async def _counts(db: AsyncSession, user: User) -> tuple[int, int]:
    if user.role == UserRole.MANUFACTURER:
        fulfilled = (await db.execute(
            select(func.count()).select_from(OrderContribution).where(
                OrderContribution.manufacturer_id == user.id, OrderContribution.delivery_confirmed == True,  # noqa: E712
            )
        )).scalar() or 0
        cancelled = (await db.execute(
            select(func.count()).select_from(OrderContribution)
            .join(Order, Order.id == OrderContribution.order_id)
            .where(
                OrderContribution.manufacturer_id == user.id,
                Order.status == OrderStatus.CANCELLED,
                OrderContribution.payment_status != ContributionPaymentStatus.COMPLETED,
            )
        )).scalar() or 0
        return fulfilled, cancelled
    if user.role == UserRole.SUPPLIER:
        rows = dict((await db.execute(
            select(Order.status, func.count()).where(
                Order.supplier_id == user.id, Order.status.in_([OrderStatus.DELIVERED, OrderStatus.CANCELLED])
            ).group_by(Order.status)
        )).all())
        return rows.get(OrderStatus.DELIVERED, 0), rows.get(OrderStatus.CANCELLED, 0)
    return 0, 0


async def recalculate(db: AsyncSession, user_id: uuid.UUID) -> TrustScore | None:
    user = await db.get(User, user_id)
    if not user:
        return None
    fulfilled, cancelled = await _counts(db, user)
    total = fulfilled + cancelled
    score = round(fulfilled / total * 100) if total else None

    record = await db.get(TrustScore, user_id)
    if record is None:
        record = TrustScore(user_id=user_id)
        db.add(record)
    record.score = score
    record.fulfilled_orders = fulfilled
    record.cancelled_orders = cancelled
    await db.flush()
    return record


async def recalculate_many(db: AsyncSession, user_ids) -> None:
    for uid in {u for u in user_ids if u}:
        await recalculate(db, uid)


async def recalculate_all(db: AsyncSession) -> int:
    ids = (await db.execute(
        select(User.id).where(User.role.in_([UserRole.MANUFACTURER, UserRole.SUPPLIER]))
    )).scalars().all()
    await recalculate_many(db, ids)
    return len(ids)


async def get(db: AsyncSession, user_id: uuid.UUID) -> TrustScoreRead:
    if not await db.get(User, user_id):
        raise NotFoundError(message="User not found.")
    record = await db.get(TrustScore, user_id)
    if record is None:
        record = await recalculate(db, user_id)
        await db.commit()
    return TrustScoreRead.model_validate(record)
