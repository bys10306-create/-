from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.core.database import Base


# A limit of -1 means "unlimited" so arithmetic stays simple.
UNLIMITED = -1


class PlanAudience(str, enum.Enum):
    STUDENT = "student"
    TEACHER = "teacher"
    SCHOOL = "school"
    PARENT = "parent"


class SubscriptionStatus(str, enum.Enum):
    PENDING = "pending"
    ACTIVE = "active"
    EXPIRED = "expired"
    CANCELED = "canceled"


class InvoiceStatus(str, enum.Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"


class Plan(Base):
    """A purchasable subscription plan with its feature limits."""

    __tablename__ = "plans"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), nullable=False, unique=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    audience = Column(String(20), default=PlanAudience.STUDENT, nullable=False)
    price_monthly = Column(Integer, default=0, nullable=False)  # IQD
    currency = Column(String(10), default="IQD", nullable=False)
    duration_days = Column(Integer, default=30, nullable=False)
    is_free = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    sort_order = Column(Integer, default=0, nullable=False)

    # Limits (-1 = unlimited)
    max_courses = Column(Integer, default=0, nullable=False)
    max_enrolled_courses = Column(Integer, default=0, nullable=False)
    max_students = Column(Integer, default=0, nullable=False)
    max_storage_mb = Column(Integer, default=0, nullable=False)
    max_ai_generations_per_month = Column(Integer, default=0, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    subscriptions = relationship("Subscription", back_populates="plan")

    __table_args__ = (
        Index("ix_plans_audience_active", "audience", "is_active"),
    )


class Subscription(Base):
    """A user's entitlement to a plan for a bounded period."""

    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    plan_id = Column(Integer, ForeignKey("plans.id", ondelete="RESTRICT"), nullable=False)
    status = Column(String(20), default=SubscriptionStatus.PENDING, nullable=False)
    starts_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    auto_renew = Column(Boolean, default=True, nullable=False)
    seats = Column(Integer, default=1, nullable=False)
    provider = Column(String(50), default="manual", nullable=False)
    external_id = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", back_populates="subscriptions")
    plan = relationship("Plan", back_populates="subscriptions")
    invoices = relationship(
        "Invoice",
        back_populates="subscription",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_subscriptions_user_id", "user_id"),
        Index("ix_subscriptions_plan_id", "plan_id"),
        Index("ix_subscriptions_user_status", "user_id", "status"),
    )


class Invoice(Base):
    """A billing document for a subscription period."""

    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, index=True)
    number = Column(String(50), nullable=False, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subscription_id = Column(
        Integer,
        ForeignKey("subscriptions.id", ondelete="SET NULL"),
        nullable=True,
    )
    plan_id = Column(Integer, ForeignKey("plans.id", ondelete="SET NULL"), nullable=True)
    amount = Column(Integer, default=0, nullable=False)
    currency = Column(String(10), default="IQD", nullable=False)
    status = Column(String(20), default=InvoiceStatus.PENDING, nullable=False)
    provider = Column(String(50), default="manual", nullable=False)
    provider_ref = Column(String(255), nullable=True)
    payment_method = Column(String(50), nullable=True)
    period_start = Column(DateTime(timezone=True), nullable=True)
    period_end = Column(DateTime(timezone=True), nullable=True)
    paid_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", back_populates="invoices")
    subscription = relationship("Subscription", back_populates="invoices")
    plan = relationship("Plan")

    __table_args__ = (
        Index("ix_invoices_user_id", "user_id"),
        Index("ix_invoices_status", "status"),
    )


class UsageCounter(Base):
    """Monthly consumption per user, reset by billing period key (YYYY-MM)."""

    __tablename__ = "usage_counters"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    period = Column(String(7), nullable=False)  # e.g. 2026-09
    ai_generations = Column(Integer, default=0, nullable=False)
    storage_bytes = Column(Integer, default=0, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="usage_counters")

    __table_args__ = (
        UniqueConstraint("user_id", "period", name="uq_usage_counters_user_period"),
        Index("ix_usage_counters_user_id", "user_id"),
    )


class PaymentEvent(Base):
    """Audit trail of gateway callbacks (webhooks and manual confirmations)."""

    __tablename__ = "payment_events"

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(50), nullable=False)
    event_type = Column(String(100), nullable=False)
    external_id = Column(String(255), nullable=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True)
    payload = Column(Text, nullable=True)
    accepted = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_payment_events_external_id", "external_id"),
        Index("ix_payment_events_invoice_id", "invoice_id"),
    )
