"""Pydantic schemas for the course marketplace (purchases, earnings, payouts)."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.billing import InvoiceResponse


class CoursePurchaseResponse(BaseModel):
    id: int
    course_id: int
    student_id: int
    invoice_id: Optional[int] = None
    amount: int
    currency: str
    status: str
    paid_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PurchaseCheckoutResponse(BaseModel):
    """What the student needs to pay for a course."""

    purchase: CoursePurchaseResponse
    invoice: InvoiceResponse
    checkout_url: Optional[str] = None
    instructions: str


class EarningResponse(BaseModel):
    id: int
    teacher_id: int
    course_id: Optional[int] = None
    purchase_id: Optional[int] = None
    amount: int
    platform_fee: int
    net_amount: int
    commission_percent: int
    status: str
    available_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EarningsSummaryResponse(BaseModel):
    """Derived balance: available earnings minus active and paid payouts."""

    pending_total: int = 0
    available_total: int = 0
    paid_out_total: int = 0
    reserved_total: int = 0
    balance: int = 0
    gross_total: int = 0
    platform_fee_total: int = 0
    net_total: int = 0
    currency: str = "IQD"


class PayoutRequest(BaseModel):
    amount: int = Field(..., ge=1)
    note: Optional[str] = Field(None, max_length=1000)


class PayoutDecisionRequest(BaseModel):
    reference: Optional[str] = Field(None, max_length=255)
    note: Optional[str] = Field(None, max_length=1000)


class PayoutResponse(BaseModel):
    id: int
    teacher_id: int
    amount: int
    status: str
    method: str
    reference: Optional[str] = None
    note: Optional[str] = None
    requested_at: Optional[datetime] = None
    processed_at: Optional[datetime] = None
    processed_by: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)
