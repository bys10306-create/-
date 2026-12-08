from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field
from enum import Enum


class SubscriptionStatusEnum(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    EXPIRED = "expired"
    CANCELED = "canceled"


class InvoiceStatusEnum(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"


class PlanResponse(BaseModel):
    id: int
    code: str
    name: str
    description: Optional[str] = None
    audience: str
    price_monthly: int
    currency: str
    duration_days: int
    is_free: bool
    max_courses: int
    max_enrolled_courses: int
    max_students: int
    max_storage_mb: int
    max_ai_generations_per_month: int

    class Config:
        from_attributes = True


class UsageMetric(BaseModel):
    """One tracked metric: `used` against the plan `limit` (-1 = unlimited)."""

    key: str
    label: str
    used: int
    limit: int
    remaining: int
    unlimited: bool


class UsageSummary(BaseModel):
    period: str
    metrics: List[UsageMetric]
    ai_generations: int
    storage_bytes: int


class SubscriptionResponse(BaseModel):
    id: int
    user_id: int
    plan_id: int
    status: SubscriptionStatusEnum
    starts_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    auto_renew: bool
    seats: int
    provider: str
    created_at: datetime

    class Config:
        from_attributes = True


class InvoiceResponse(BaseModel):
    id: int
    number: str
    user_id: int
    subscription_id: Optional[int] = None
    plan_id: Optional[int] = None
    amount: int
    currency: str
    status: InvoiceStatusEnum
    provider: str
    payment_method: Optional[str] = None
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    paid_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class CurrentPlanResponse(BaseModel):
    """Everything the frontend needs for the billing screen."""

    plan: PlanResponse
    subscription: Optional[SubscriptionResponse] = None
    usage: UsageSummary
    days_remaining: Optional[int] = None
    can_create_course: bool = True
    can_generate_ai: bool = True


class SubscribeRequest(BaseModel):
    plan_code: str = Field(..., min_length=1, max_length=50)
    seats: int = Field(1, ge=1, le=1000)
    payment_method: Optional[str] = Field(None, max_length=50)


class CheckoutResponse(BaseModel):
    invoice: InvoiceResponse
    subscription: SubscriptionResponse
    checkout_url: Optional[str] = None
    instructions: str


class ConfirmInvoiceRequest(BaseModel):
    payment_method: Optional[str] = Field(None, max_length=50)
    provider_ref: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = Field(None, max_length=2000)


class ExtendSubscriptionRequest(BaseModel):
    days: int = Field(30, ge=1, le=1095)
    notes: Optional[str] = Field(None, max_length=2000)


class AdminSubscriptionResponse(BaseModel):
    id: int
    user_id: int
    username: Optional[str] = None
    plan_code: str
    plan_name: str
    status: SubscriptionStatusEnum
    starts_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    auto_renew: bool
    seats: int
    provider: str
    created_at: datetime


class BillingSummaryResponse(BaseModel):
    """Platform-level counters for the admin dashboard."""

    active_subscriptions: int
    paid_invoices: int
    pending_invoices: int
    revenue_total: int
    currency: str
    subscriptions_by_plan: dict


class WebhookResponse(BaseModel):
    accepted: bool
    event: str
    invoice_number: Optional[str] = None
    detail: Optional[str] = None
