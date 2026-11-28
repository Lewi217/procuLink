import uuid
from datetime import datetime
from typing import Optional, List

from app.models.order import OrderStatus, ContributionPaymentStatus
from app.utils.responses import CamelModel


class OrderContributionRead(CamelModel):
    id: uuid.UUID
    order_id: uuid.UUID
    manufacturer_id: uuid.UUID
    manufacturer_name: Optional[str] = None
    rfq_id: uuid.UUID
    quantity: int
    amount_due: float
    payment_status: ContributionPaymentStatus
    delivery_confirmed: bool
    delivery_confirmed_at: Optional[datetime] = None


class OrderItemSummary(CamelModel):
    catalog_item_id: uuid.UUID
    name: str
    unit: str
    retail_price_per_unit: float
    bulk_price_per_unit: float


class OrderRead(CamelModel):
    id: uuid.UUID
    pool_id: uuid.UUID
    supplier_id: uuid.UUID
    supplier_name: Optional[str] = None
    total_amount: float
    status: OrderStatus
    created_at: datetime
    updated_at: datetime
    # Enrichment for clients
    item: Optional[OrderItemSummary] = None
    total_quantity: Optional[int] = None
    locked_at: Optional[datetime] = None
    my_contribution: Optional[OrderContributionRead] = None
    contributions: Optional[List[OrderContributionRead]] = None


class OrderStatusUpdate(CamelModel):
    status: OrderStatus
