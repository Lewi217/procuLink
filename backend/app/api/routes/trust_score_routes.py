import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db_dep as get_db, get_current_user, require_internal_or_admin
from app.models.user import User
from app.schemas.trust_score import TrustScoreRead, RecalculateRequest
from app.services import trust_score_service
from app.utils.responses import ok

router = APIRouter(prefix="/trust-score", tags=["Trust Score"])


@router.get("/{user_id}")
async def get_trust_score(user_id: uuid.UUID, db: AsyncSession = Depends(get_db), _: User = Depends(get_current_user)):
    return ok(await trust_score_service.get(db, user_id))


@router.post("/recalculate", dependencies=[Depends(require_internal_or_admin)])
async def recalculate(body: RecalculateRequest | None = None, db: AsyncSession = Depends(get_db)):
    """Internal — recalculates one user (userId) or everyone."""
    if body and body.user_id:
        record = await trust_score_service.recalculate(db, body.user_id)
        await db.commit()
        return ok(TrustScoreRead.model_validate(record) if record else None)
    count = await trust_score_service.recalculate_all(db)
    await db.commit()
    return ok({"recalculated": count})
