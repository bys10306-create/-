"""Course marketplace: paid purchases, teacher earnings and payouts.

Money flow
----------
A student pays for a course through the existing billing `Invoice`, confirmed
by an admin or a signed gateway webhook. Once the invoice is paid a
`CoursePurchase` is fulfilled (enrollment created) and a `TeacherEarning`
records the split between the platform and the course owner.

The teacher's withdrawable balance is derived, never stored:

    balance = sum(net of available earnings) - sum(active/paid payouts)

so it stays correct even after refunds and partial payouts.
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


class PurchaseStatus(str, enum.Enum):
    PENDING = "pending"
    PAID = "paid"
    REFUNDED = "refunded"
    FAILED = "failed"


class EarningStatus(str, enum.Enum):
    PENDING = "pending"       # inside the hold window (refund protection)
    AVAILABLE = "available"   # withdrawable
    REVERSED = "reversed"     # refunded purchase


class PayoutStatus(str, enum.Enum):
    REQUESTED = "requested"
    APPROVED = "approved"
    PAID = "paid"
    REJECTED = "rejected"


class CoursePurchase(Base):
    """One paid enrollment in a course, linked to its payment invoice."""

    __tablename__ = "course_purchases"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    student_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    invoice_id = Column(Integer, ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True)
    amount = Column(Integer, default=0, nullable=False)
    currency = Column(String(10), default="IQD", nullable=False)
    status = Column(String(20), default=PurchaseStatus.PENDING, nullable=False)
    paid_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    course = relationship("Course")
    student = relationship("User", foreign_keys=[student_id])
    invoice = relationship("Invoice")
    earning = relationship(
        "TeacherEarning",
        back_populates="purchase",
        uselist=False,
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("course_id", "student_id", name="uq_course_purchases_course_student"),
        UniqueConstraint("invoice_id", name="uq_course_purchases_invoice"),
        Index("ix_course_purchases_student", "student_id"),
        Index("ix_course_purchases_status", "status"),
    )


class TeacherEarning(Base):
    """Ledger line for the teacher's share of one paid course purchase."""

    __tablename__ = "teacher_earnings"

    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="SET NULL"), nullable=True)
    purchase_id = Column(
        Integer,
        ForeignKey("course_purchases.id", ondelete="SET NULL"),
        nullable=True,
    )
    # Snapshot of the split so later settings changes never rewrite history.
    amount = Column(Integer, default=0, nullable=False)
    platform_fee = Column(Integer, default=0, nullable=False)
    net_amount = Column(Integer, default=0, nullable=False)
    commission_percent = Column(Integer, default=0, nullable=False)
    status = Column(String(20), default=EarningStatus.PENDING, nullable=False)
    available_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    teacher = relationship("User", foreign_keys=[teacher_id])
    course = relationship("Course")
    purchase = relationship("CoursePurchase", back_populates="earning")

    __table_args__ = (
        UniqueConstraint("purchase_id", name="uq_teacher_earnings_purchase"),
        Index("ix_teacher_earnings_teacher_status", "teacher_id", "status"),
        Index("ix_teacher_earnings_course", "course_id"),
    )


class Payout(Base):
    """A withdrawal request from a teacher, settled manually or by gateway."""

    __tablename__ = "payouts"

    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    amount = Column(Integer, default=0, nullable=False)
    status = Column(String(20), default=PayoutStatus.REQUESTED, nullable=False)
    method = Column(String(50), default="manual", nullable=False)
    reference = Column(String(255), nullable=True)
    note = Column(String(1000), nullable=True)
    requested_at = Column(DateTime(timezone=True), server_default=func.now())
    processed_at = Column(DateTime(timezone=True), nullable=True)
    processed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    teacher = relationship("User", foreign_keys=[teacher_id])
    processed_by_user = relationship("User", foreign_keys=[processed_by])

    __table_args__ = (
        Index("ix_payouts_teacher_status", "teacher_id", "status"),
        Index("ix_payouts_status", "status"),
    )
