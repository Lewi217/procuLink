import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import Order, OrderContribution, OrderStatus, ContributionPaymentStatus
from app.models.pool import PoolStatus
from app.models.rfq import RFQStatus
from app.models.user import User, UserRole
from app.repositories import order_repository, pool_repository, catalog_repository, user_repository, rfq_repository
from app.schemas.order import OrderRead, OrderContributionRead, OrderItemSummary
from app.services import trust_score_service
from app.utils.exceptions import NotFoundError, ForbiddenError, ValidationError

# Transitions a supplier may make on their own orders.
# AWAITING_PAYMENT → PAID is reserved for the payments module (or an admin override).
SUPPLIER_TRANSITIONS = {
    OrderStatus.AWAITING_PAYMENT: {OrderStatus.CANCELLED},
    OrderStatus.PAID: {OrderStatus.FULFILLED, OrderStatus.CANCELLED},
    OrderStatus.FULFILLED: {OrderStatus.DELIVERED},
}
ADMIN_TRANSITIONS = {
    OrderStatus.AWAITING_PAYMENT: {OrderStatus.PAID, OrderStatus.CANCELLED},
    OrderStatus.PAID: {OrderStatus.FULFILLED, OrderStatus.CANCELLED},
    OrderStatus.FULFILLED: {OrderStatus.DELIVERED, OrderStatus.CANCELLED},
}


def _uuid(value) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise NotFoundError("Order not found.")


async def to_reads(db: AsyncSession, orders: list[Order], viewer: User) -> list[OrderRead]:
    if not orders:
        return []
    pools = {p.id: p for p in (await pool_repository.get_list(db, pool_ids={o.pool_id for o in orders}, page_size=1000))[0]}
    items = await catalog_repository.get_many(db, {p.catalog_item_id for p in pools.values()})
    contribs = await order_repository.contributions_for(db, [o.id for o in orders])
    user_ids = {o.supplier_id for o in orders} | {c.manufacturer_id for cs in contribs.values() for c in cs}
    users = await user_repository.get_many(db, user_ids)
    sees_all = viewer.role == UserRole.ADMIN

    out = []
    for o in orders:
        pool = pools.get(o.pool_id)
        item = items.get(pool.catalog_item_id) if pool else None
        sup = users.get(o.supplier_id)
        cs = [
            OrderContributionRead.model_validate(c).model_copy(update={
                "manufacturer_name": (lambda u: (u.business_name or u.full_name) if u else None)(users.get(c.manufacturer_id))
            })
            for c in contribs.get(o.id, [])
        ]
        read = OrderRead.model_validate(o)
        read.supplier_name = (sup.business_name or sup.full_name) if sup else None
        read.total_quantity = sum(c.quantity for c in cs)
        read.locked_at = pool.locked_at if pool else None
        if item:
            read.item = OrderItemSummary(
                catalog_item_id=item.id, name=item.name, unit=item.unit.value,
                retail_price_per_unit=float(item.retail_price_per_unit),
                bulk_price_per_unit=float(item.bulk_price_per_unit),
            )
        read.my_contribution = next((c for c in cs if c.manufacturer_id == viewer.id), None)
        read.contributions = cs if (sees_all or o.supplier_id == viewer.id) else None
        out.append(read)
    return out


async def _get_visible(db: AsyncSession, order_id, viewer: User, for_update: bool = False) -> Order:
    order = await order_repository.get_by_id(db, _uuid(order_id), for_update=for_update)
    if not order:
        raise NotFoundError("Order not found.")
    if viewer.role == UserRole.ADMIN or order.supplier_id == viewer.id:
        return order
    contribs = (await order_repository.contributions_for(db, [order.id])).get(order.id, [])
    if any(c.manufacturer_id == viewer.id for c in contribs):
        return order
    raise ForbiddenError("You do not have access to this order.")


async def get_order(db: AsyncSession, order_id, viewer: User) -> OrderRead:
    order = await _get_visible(db, order_id, viewer)
    return (await to_reads(db, [order], viewer))[0]


async def list_mine(db, viewer: User, status, page, page_size):
    orders, total = await order_repository.list_for_manufacturer(db, viewer.id, status, page, page_size)
    return await to_reads(db, orders, viewer), total


async def list_supplier(db, viewer: User, status, page, page_size):
    orders, total = await order_repository.list_for_supplier(db, viewer.id, status, page, page_size)
    return await to_reads(db, orders, viewer), total


async def list_all(db, viewer: User, status, page, page_size):
    orders, total = await order_repository.list_all(db, status, page, page_size)
    return await to_reads(db, orders, viewer), total


async def update_status(db: AsyncSession, order_id, viewer: User, new_status: OrderStatus) -> OrderRead:
    order = await order_repository.get_by_id(db, _uuid(order_id), for_update=True)
    if not order:
        raise NotFoundError("Order not found.")
    if viewer.role != UserRole.ADMIN and order.supplier_id != viewer.id:
        raise ForbiddenError("You can only update your own orders.")

    rules = ADMIN_TRANSITIONS if viewer.role == UserRole.ADMIN else SUPPLIER_TRANSITIONS
    if new_status == order.status:
        return (await to_reads(db, [order], viewer))[0]
    if new_status not in rules.get(order.status, set()):
        hint = ""
        if order.status == OrderStatus.AWAITING_PAYMENT and new_status == OrderStatus.FULFILLED:
            hint = " The order must be paid first."
        raise ValidationError(
            message=f"Cannot change order from {order.status.value} to {new_status.value}.{hint}",
            fields={"status": "Invalid transition"},
        )

    order.status = new_status
    pool = await pool_repository.get_by_id(db, order.pool_id, for_update=True)
    contribs = (await order_repository.contributions_for(db, [order.id])).get(order.id, [])

    if new_status == OrderStatus.CANCELLED:
        if pool:
            pool.status = PoolStatus.EXPIRED
            await rfq_repository.set_status_in_pool(db, pool.id, [RFQStatus.LOCKED], RFQStatus.CANCELLED)
        for c in contribs:
            if c.payment_status == ContributionPaymentStatus.PENDING:
                c.payment_status = ContributionPaymentStatus.CANCELLED
    elif new_status == OrderStatus.PAID:
        # Only reachable via the admin override (payment confirmed outside the app) until the
        # payments module drives this transition from PayHero callbacks.
        for c in contribs:
            if c.payment_status == ContributionPaymentStatus.PENDING:
                c.payment_status = ContributionPaymentStatus.COMPLETED
    elif new_status == OrderStatus.DELIVERED and pool:
        pool.status = PoolStatus.FULFILLED

    await db.flush()
    if new_status in (OrderStatus.CANCELLED, OrderStatus.DELIVERED):
        await trust_score_service.recalculate_many(db, [order.supplier_id] + [c.manufacturer_id for c in contribs])
    await db.commit()
    await db.refresh(order)
    return (await to_reads(db, [order], viewer))[0]


async def confirm_delivery(db: AsyncSession, order_id, contribution_id, viewer: User) -> OrderContributionRead:
    order = await order_repository.get_by_id(db, _uuid(order_id), for_update=True)
    if not order:
        raise NotFoundError("Order not found.")
    contrib = await order_repository.get_contribution(db, _uuid(contribution_id))
    if not contrib or contrib.order_id != order.id:
        raise NotFoundError("Contribution not found on this order.")
    if contrib.manufacturer_id != viewer.id:
        raise ForbiddenError("Only the manufacturer who placed this request can confirm delivery.")
    if order.status not in (OrderStatus.FULFILLED, OrderStatus.DELIVERED):
        raise ValidationError(
            message="The supplier has not dispatched this order yet.", fields={"status": order.status.value}
        )

    if not contrib.delivery_confirmed:
        contrib.delivery_confirmed = True
        contrib.delivery_confirmed_at = datetime.now(timezone.utc)
        rfq = await rfq_repository.get_by_id(db, contrib.rfq_id)
        if rfq:
            rfq.status = RFQStatus.FULFILLED
        await db.flush()

        all_contribs = (await order_repository.contributions_for(db, [order.id])).get(order.id, [])
        if all(c.delivery_confirmed for c in all_contribs) and order.status != OrderStatus.DELIVERED:
            order.status = OrderStatus.DELIVERED
            pool = await pool_repository.get_by_id(db, order.pool_id)
            if pool:
                pool.status = PoolStatus.FULFILLED
            await db.flush()
        await trust_score_service.recalculate_many(db, [viewer.id, order.supplier_id])
        await db.commit()
        await db.refresh(contrib)

    manufacturer = viewer.business_name or viewer.full_name
    return OrderContributionRead.model_validate(contrib).model_copy(update={"manufacturer_name": manufacturer})
