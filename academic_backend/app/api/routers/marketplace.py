"""Teacher-side marketplace endpoints: earnings and payout requests."""
from typing import List, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routers.auth import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.marketplace import (
    EarningResponse,
    EarningsSummaryResponse,
    PayoutRequest,
    PayoutResponse,
)
from app.services.marketplace_service import MarketplaceService

router = APIRouter(prefix="/teacher", tags=["Teacher Marketplace"])


def _require_auth(current_user: Optional[User]) -> User:
    from fastapi import HTTPException

    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user


@router.get("/earnings", response_model=List[EarningResponse])
async def list_my_earnings(
    status: Optional[str] = None,
    limit: int = 100,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Earnings ledger of the signed-in teacher."""
    user = _require_auth(current_user)
    return [
        EarningResponse.model_validate(row)
        for row in MarketplaceService(db).list_earnings(user.id, status=status, limit=limit)
    ]


@router.get("/earnings/summary", response_model=EarningsSummaryResponse)
async def my_earnings_summary(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Totals and withdrawable balance (derived from the ledger)."""
    user = _require_auth(current_user)
    return EarningsSummaryResponse(**MarketplaceService(db).summary(user.id))


@router.get("/payouts", response_model=List[PayoutResponse])
async def list_my_payouts(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = _require_auth(current_user)
    return [
        PayoutResponse.model_validate(row)
        for row in MarketplaceService(db).list_payouts(teacher_id=user.id)
    ]


@router.post("/payouts", response_model=PayoutResponse)
async def request_payout(
    data: PayoutRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ask for a withdrawal; an admin settles it."""
    user = _require_auth(current_user)
    payout = MarketplaceService(db).request_payout(user, data.amount, note=data.note)
    return PayoutResponse.model_validate(payout)
