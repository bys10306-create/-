"""Activation code endpoints: redeem (user) and manage batches (admin)."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routers.auth import get_current_user
from app.core.database import get_db
from app.models.activation import ActivationCode
from app.models.user import User
from app.schemas.activation import (
    ActivationCodeResponse,
    CodeBatchRequest,
    CodeBatchResponse,
    RedeemRequest,
    RedeemResponse,
)
from app.services.code_service import CodeService

router = APIRouter(prefix="/billing", tags=["Activation Codes"])


def _require_auth(current_user: Optional[User]) -> User:
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user


def _require_admin(current_user: Optional[User]) -> User:
    user = _require_auth(current_user)
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


@router.post("/redeem", response_model=RedeemResponse)
async def redeem_code(
    data: RedeemRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Activate a prepaid card (plan subscription or one course)."""
    user = _require_auth(current_user)
    result = CodeService(db).redeem(user, data.code)
    return RedeemResponse(**result)


# --------------------------------------------------------------------- admin
@router.post("/admin/codes/batch", response_model=CodeBatchResponse)
async def admin_create_code_batch(
    data: CodeBatchRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate a batch of prepaid codes. The plaintext list is returned once."""
    admin = _require_admin(current_user)
    plaintext, created = CodeService(db).create_batch(admin, data)
    return CodeBatchResponse(
        batch_label=created[0].batch_label if created else data.batch_label,
        codes=plaintext,
        created=[ActivationCodeResponse.model_validate(code) for code in created],
    )


@router.get("/admin/codes", response_model=List[ActivationCodeResponse])
async def admin_list_codes(
    status: Optional[str] = None,
    batch_label: Optional[str] = None,
    kind: Optional[str] = None,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(current_user)
    return [
        ActivationCodeResponse.model_validate(code)
        for code in CodeService(db).list_codes(status=status, batch_label=batch_label, kind=kind)
    ]


@router.post("/admin/codes/{code_id}/disable", response_model=ActivationCodeResponse)
async def admin_disable_code(
    code_id: int,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(current_user)
    service = CodeService(db)
    code: Optional[ActivationCode] = service.get_code(code_id)
    if code is None:
        raise HTTPException(status_code=404, detail="Code not found")
    return ActivationCodeResponse.model_validate(service.disable(code))
