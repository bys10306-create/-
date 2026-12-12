"""Activation codes: prepaid cards sold through agents and stationery shops.

The plaintext code is shown once at generation and never stored; only a
SHA-256 hash plus the last four characters (for support) are kept.
"""
import enum

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class CodeKind(str, enum.Enum):
    PLAN = "plan"      # activates/extends a subscription plan
    COURSE = "course"  # unlocks one course (purchase + teacher earning)


class CodeStatus(str, enum.Enum):
    ACTIVE = "active"
    DISABLED = "disabled"
    EXHAUSTED = "exhausted"


class ActivationCode(Base):
    __tablename__ = "activation_codes"

    id = Column(Integer, primary_key=True, index=True)
    code_hash = Column(String(64), nullable=False)
    code_last4 = Column(String(4), nullable=False)
    kind = Column(String(20), nullable=False)
    plan_id = Column(Integer, ForeignKey("plans.id", ondelete="SET NULL"), nullable=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="SET NULL"), nullable=True)
    # What the student paid the agent; also the base of the teacher earning.
    face_value = Column(Integer, default=0, nullable=False)
    duration_days = Column(Integer, nullable=True)  # optional plan override
    batch_label = Column(String(100), nullable=True)
    max_uses = Column(Integer, default=1, nullable=False)
    used_count = Column(Integer, default=0, nullable=False)
    status = Column(String(20), default=CodeStatus.ACTIVE, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    plan = relationship("Plan")
    course = relationship("Course")
    redemptions = relationship("CodeRedemption", back_populates="code", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("code_hash", name="uq_activation_codes_hash"),
        Index("ix_activation_codes_status", "status"),
        Index("ix_activation_codes_batch", "batch_label"),
    )


class CodeRedemption(Base):
    __tablename__ = "code_redemptions"

    id = Column(Integer, primary_key=True, index=True)
    code_id = Column(Integer, ForeignKey("activation_codes.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subscription_id = Column(Integer, ForeignKey("subscriptions.id", ondelete="SET NULL"), nullable=True)
    course_purchase_id = Column(Integer, ForeignKey("course_purchases.id", ondelete="SET NULL"), nullable=True)
    enrollment_id = Column(Integer, ForeignKey("enrollments.id", ondelete="SET NULL"), nullable=True)
    redeemed_at = Column(DateTime(timezone=True), server_default=func.now())

    code = relationship("ActivationCode", back_populates="redemptions")
    user = relationship("User")

    __table_args__ = (
        UniqueConstraint("code_id", "user_id", name="uq_code_redemptions_code_user"),
        Index("ix_code_redemptions_user", "user_id"),
    )
