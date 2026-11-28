from pydantic import Field

from app.utils.responses import CamelModel


class UserStatusUpdate(CamelModel):
    status: str = Field(..., pattern="^(ACTIVE|SUSPENDED)$")


class DashboardStats(CamelModel):
    total_users: int
    active_pools: int
    orders_this_month: int
    gmv_this_month: float
