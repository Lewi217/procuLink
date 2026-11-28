import uuid
from datetime import datetime
from typing import Optional

from app.models.pool import PoolStatus
from app.utils.responses import CamelModel


class PoolRead(CamelModel):
    id: uuid.UUID
    catalog_item_id: uuid.UUID
    supplier_id: uuid.UUID
    total_quantity: int
    threshold_quantity: int
    status: PoolStatus
    locked_at: Optional[datetime] = None
    created_at: datetime
    # Convenience fields for clients (not in the core entity, additive only)
    catalog_item_name: Optional[str] = None
    unit: Optional[str] = None
    bulk_price_per_unit: Optional[float] = None
    retail_price_per_unit: Optional[float] = None
    supplier_name: Optional[str] = None
    percent_complete: Optional[int] = None
    contributing_manufacturer_count: Optional[int] = None


class PoolProgress(CamelModel):
    pool_id: uuid.UUID
    total_quantity: int
    threshold_quantity: int
    percent_complete: int
    contributing_manufacturer_count: int


class PoolJoinRequest(CamelModel):
    rfq_id: uuid.UUID
