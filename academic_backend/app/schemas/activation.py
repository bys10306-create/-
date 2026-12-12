"""Schemas for activation codes (prepaid cards)."""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CodeBatchRequest(BaseModel):
    kind: str = Field(..., pattern="^(plan|course)$")
    count: int = Field(10, ge=1, le=500)
    plan_id: Optional[int] = None
    course_id: Optional[int] = None
    face_value: int = Field(0, ge=0)
    duration_days: Optional[int] = Field(None, ge=1, le=1095)
    batch_label: Optional[str] = Field(None, max_length=100)
    expires_at: Optional[datetime] = None
    max_uses: int = Field(1, ge=1, le=1000)


class ActivationCodeResponse(BaseModel):
    id: int
    code_last4: str
    kind: str
    plan_id: Optional[int] = None
    course_id: Optional[int] = None
    face_value: int
    duration_days: Optional[int] = None
    batch_label: Optional[str] = None
    max_uses: int
    used_count: int
    status: str
    expires_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class CodeBatchResponse(BaseModel):
    """Plaintext codes are returned exactly once, right after generation."""

    batch_label: Optional[str] = None
    codes: List[str]
    created: List[ActivationCodeResponse]


class RedeemRequest(BaseModel):
    code: str = Field(..., min_length=4, max_length=64)


class RedeemResponse(BaseModel):
    kind: str
    message: str
    subscription_id: Optional[int] = None
    course_id: Optional[int] = None
    enrollment_id: Optional[int] = None
