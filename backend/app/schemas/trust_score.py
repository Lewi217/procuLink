import uuid
from datetime import datetime
from typing import Optional

from app.utils.responses import CamelModel

FORMULA = "fulfilledOrders / (fulfilledOrders + cancelledOrders) * 100"


class TrustScoreRead(CamelModel):
    user_id: uuid.UUID
    score: Optional[int] = None
    fulfilled_orders: int
    cancelled_orders: int
    formula: str = FORMULA
    updated_at: Optional[datetime] = None


class RecalculateRequest(CamelModel):
    user_id: Optional[uuid.UUID] = None
