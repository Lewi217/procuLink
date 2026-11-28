from typing import Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db_dep as get_db, get_current_user, require_manufacturer
from app.models.user import User
from app.schemas.rfq import RFQParseRequest, RFQParseResponse, RFQCreate, RFQUpdate, RFQRead
from app.services import rfq_service
from app.utils.responses import ok, paginated

router = APIRouter(prefix="/rfq", tags=["RFQ"])


@router.post("/parse")
async def parse_rfq(body: RFQParseRequest, db: AsyncSession = Depends(get_db), _: User = Depends(require_manufacturer)):
    """Parse free text (English/Swahili) into a draft RFQ. Nothing is saved. 422 PARSE_FAILED → pick manually."""
    result = await rfq_service.parse_rfq(db, body.raw_text)
    return ok(RFQParseResponse.model_validate(result))


@router.post("", status_code=status.HTTP_201_CREATED)
async def submit_rfq(body: RFQCreate, db: AsyncSession = Depends(get_db), current_user: User = Depends(require_manufacturer)):
    """Submit a confirmed RFQ; joins (or opens) the pool for the item and auto-locks it at threshold."""
    rfq = await rfq_service.submit_rfq(db, current_user, body)
    return ok(RFQRead.from_model(rfq))


@router.get("/mine")
async def list_my_rfqs(
    status: Optional[str] = Query(None, description="PARSED, POOLING, LOCKED, CANCELLED, FULFILLED (comma-separated)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manufacturer),
):
    rfqs, total = await rfq_service.list_mine(db, current_user, status, page, page_size)
    return paginated([RFQRead.from_model(r) for r in rfqs], total, page, page_size)


@router.get("/{rfq_id}")
async def get_rfq(rfq_id: str, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return ok(RFQRead.from_model(await rfq_service.get_rfq(db, rfq_id, current_user)))


@router.put("/{rfq_id}")
async def update_rfq(rfq_id: str, body: RFQUpdate, db: AsyncSession = Depends(get_db),
                     current_user: User = Depends(require_manufacturer)):
    """Only while PARSED or POOLING. 409 POOL_ALREADY_LOCKED afterwards."""
    return ok(RFQRead.from_model(await rfq_service.update_rfq(db, rfq_id, current_user, body)))


@router.delete("/{rfq_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_rfq(rfq_id: str, db: AsyncSession = Depends(get_db), current_user: User = Depends(require_manufacturer)):
    """Cancel; removes the quantity from the pool. 409 once the pool has locked."""
    await rfq_service.cancel_rfq(db, rfq_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
