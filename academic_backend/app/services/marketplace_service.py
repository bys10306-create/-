"""Course marketplace: paid enrollments, teacher earnings and payouts."""
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.billing import Invoice, InvoiceStatus
from app.models.course import Course, Enrollment
from app.models.marketplace import (
    CoursePurchase,
    EarningStatus,
    Payout,
    PayoutStatus,
    PurchaseStatus,
    TeacherEarning,
)
from app.models.user import User
from app.services.notification_service import (
    NotificationService,
    TYPE_MARKETPLACE,
    TYPE_PAYOUT,
)
from app.services.payment_gateway import CheckoutSession, get_gateway
from app.services.subscription_service import SubscriptionService

logger = logging.getLogger(__name__)

ACTIVE_PAYOUT_STATUSES = (
    PayoutStatus.REQUESTED,
    PayoutStatus.APPROVED,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: Optional[datetime]) -> Optional[datetime]:
    """SQLite drops timezone info; treat naive timestamps as UTC."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


class MarketplaceService:
    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------- purchases
    def get_purchase(self, course_id: int, student_id: int) -> Optional[CoursePurchase]:
        return (
            self.db.query(CoursePurchase)
            .filter(
                CoursePurchase.course_id == course_id,
                CoursePurchase.student_id == student_id,
            )
            .first()
        )

    def get_purchase_by_invoice(self, invoice_id: int) -> Optional[CoursePurchase]:
        return (
            self.db.query(CoursePurchase)
            .filter(CoursePurchase.invoice_id == invoice_id)
            .first()
        )

    def has_access(self, course: Optional[Course], user: Optional[User]) -> bool:
        """Whether a user may consume a course (free, owner/admin, or paid)."""
        if course is None or user is None:
            return False
        if course.instructor_id == user.id or user.role == "admin":
            return True
        if int(course.price or 0) <= 0:
            return True
        purchase = self.get_purchase(course.id, user.id)
        return purchase is not None and purchase.status == PurchaseStatus.PAID

    def create_purchase(
        self,
        user: User,
        course: Optional[Course],
    ) -> tuple:
        """Create (or resume) the pending invoice for a paid course.

        Returns `(purchase, invoice, checkout)`. The invoice is the single
        payment document; an admin confirmation or a signed webhook fulfils it.
        """
        if course is None:
            raise HTTPException(status_code=404, detail="Course not found")
        if not settings.COURSE_PAYMENTS_ENABLED:
            raise HTTPException(status_code=400, detail="شراء الدورات غير مفعّل حالياً")
        if course.instructor_id == user.id or user.role == "admin":
            raise HTTPException(status_code=400, detail="أنت تملك هذه الدورة بالفعل")
        if not course.is_published:
            raise HTTPException(status_code=403, detail="Course is not available for purchase")
        if int(course.price or 0) <= 0:
            raise HTTPException(status_code=400, detail="هذه الدورة مجانية، يمكنك التسجيل مباشرة")

        purchase = self.get_purchase(course.id, user.id)
        if purchase is not None and purchase.status == PurchaseStatus.PAID:
            raise HTTPException(status_code=409, detail="لقد اشتريت هذه الدورة بالفعل")

        enrollment = self.db.query(Enrollment).filter(
            Enrollment.course_id == course.id,
            Enrollment.student_id == user.id,
        ).first()
        if enrollment is None:
            # Same plan limit as a free enrollment: pay before exceeding it.
            SubscriptionService(self.db).enforce(user, "enrolled_courses")

        if (
            purchase is not None
            and purchase.status == PurchaseStatus.PENDING
            and purchase.invoice is not None
            and purchase.invoice.status == InvoiceStatus.PENDING
        ):
            invoice = purchase.invoice
        else:
            invoice = SubscriptionService(self.db).create_custom_invoice(user, int(course.price))
            if purchase is None:
                purchase = CoursePurchase(
                    course_id=course.id,
                    student_id=user.id,
                    invoice_id=invoice.id,
                    amount=int(course.price),
                    currency=invoice.currency,
                    status=PurchaseStatus.PENDING,
                )
                self.db.add(purchase)
            else:
                purchase.invoice_id = invoice.id
                purchase.amount = int(course.price)
                purchase.currency = invoice.currency
                purchase.status = PurchaseStatus.PENDING
                purchase.paid_at = None
            self.db.commit()
            self.db.refresh(purchase)

        checkout = get_gateway().create_checkout(invoice, None)
        return purchase, invoice, checkout

    def purchase_checkout(self, user: User, course: Optional[Course]) -> tuple:
        """Status of the current purchase plus a checkout session if pending."""
        if course is None:
            raise HTTPException(status_code=404, detail="Course not found")
        purchase = self.get_purchase(course.id, user.id)
        if purchase is None:
            raise HTTPException(status_code=404, detail="لا يوجد شراء لهذه الدورة")
        checkout = CheckoutSession(
            url=None,
            instructions=settings.BILLING_PAYMENT_INSTRUCTIONS,
            provider=purchase.invoice.provider if purchase.invoice else settings.PAYMENT_PROVIDER,
            reference=purchase.invoice.number if purchase.invoice else None,
        )
        return purchase, checkout

    def fulfill_invoice(self, invoice: Invoice) -> Optional[CoursePurchase]:
        """Complete a paid course invoice: enroll the student and split the money.

        Idempotent: webhook retries and double admin confirmations are safe.
        Called right after `SubscriptionService.mark_invoice_paid`.
        """
        purchase = self.get_purchase_by_invoice(invoice.id)
        if purchase is None:
            return None
        if purchase.status == PurchaseStatus.PAID:
            return purchase

        purchase.status = PurchaseStatus.PAID
        purchase.paid_at = _utcnow()
        self._ensure_enrollment(purchase)
        self._record_earning(purchase)
        self.db.commit()
        self.db.refresh(purchase)

        course = purchase.course
        title = course.title if course else f"الدورة #{purchase.course_id}"
        # Notify only after the money state is committed: a notification
        # failure must never roll back the purchase.
        NotificationService(self.db).create(
            user_id=purchase.student_id,
            type=TYPE_MARKETPLACE,
            title="تم تفعيل دورتك",
            body=f"تم تأكيد الدفع وفتح دورة «{title}» لك.",
            link=f"/courses/{purchase.course_id}",
        )
        if purchase.earning is not None:
            NotificationService(self.db).create(
                user_id=purchase.earning.teacher_id,
                type=TYPE_MARKETPLACE,
                title="بيع جديد في دورتك",
                body=(
                    f"تم شراء دورة «{title}». صافي حصتك: "
                    f"{purchase.earning.net_amount} {purchase.currency}."
                ),
                link="/teacher",
            )
        return purchase

    def _ensure_enrollment(self, purchase: CoursePurchase) -> Enrollment:
        enrollment = self.db.query(Enrollment).filter(
            Enrollment.course_id == purchase.course_id,
            Enrollment.student_id == purchase.student_id,
        ).first()
        if enrollment is None:
            enrollment = Enrollment(
                course_id=purchase.course_id,
                student_id=purchase.student_id,
                status="active",
                progress_percent=0,
            )
            self.db.add(enrollment)
        elif enrollment.status in {"revoked", "canceled"}:
            enrollment.status = "active"
        self.db.flush()
        return enrollment

    def _record_earning(self, purchase: CoursePurchase) -> Optional[TeacherEarning]:
        course = purchase.course or self.db.query(Course).filter(Course.id == purchase.course_id).first()
        if course is None or not course.instructor_id:
            return None
        existing = self.db.query(TeacherEarning).filter(
            TeacherEarning.purchase_id == purchase.id,
        ).first()
        if existing is not None:
            return existing

        percent = max(0, min(int(settings.PLATFORM_COMMISSION_PERCENT), 100))
        fee = int(round(purchase.amount * percent / 100))
        net = purchase.amount - fee
        hold_days = max(int(settings.EARNINGS_HOLD_DAYS), 0)
        earning = TeacherEarning(
            teacher_id=course.instructor_id,
            course_id=course.id,
            purchase_id=purchase.id,
            amount=purchase.amount,
            platform_fee=fee,
            net_amount=net,
            commission_percent=percent,
            status=EarningStatus.PENDING,
            available_at=_utcnow() + timedelta(days=hold_days),
        )
        self.db.add(earning)
        self.db.flush()
        return earning

    def refund_invoice(self, invoice: Invoice) -> CoursePurchase:
        """Reverse a paid course purchase (admin only). Subscriptions are untouched."""
        purchase = self.get_purchase_by_invoice(invoice.id)
        if purchase is None:
            raise HTTPException(status_code=400, detail="هذه الفاتورة ليست شراء دورة")
        if purchase.status != PurchaseStatus.PAID:
            raise HTTPException(status_code=400, detail="لا يمكن استرداد شراء غير مدفوع")

        invoice.status = InvoiceStatus.REFUNDED
        purchase.status = PurchaseStatus.REFUNDED
        if purchase.earning is not None:
            purchase.earning.status = EarningStatus.REVERSED
        enrollment = self.db.query(Enrollment).filter(
            Enrollment.course_id == purchase.course_id,
            Enrollment.student_id == purchase.student_id,
        ).first()
        if enrollment is not None:
            enrollment.status = "revoked"
        self.db.commit()
        self.db.refresh(purchase)
        NotificationService(self.db).create(
            user_id=purchase.student_id,
            type=TYPE_MARKETPLACE,
            title="تم استرداد مبلغ الدورة",
            body="أُغلق وصولك إلى الدورة بعد الاسترداد.",
            link="/courses",
        )
        return purchase

    # --------------------------------------------------------------- earnings
    def refresh_earnings(self, teacher_id: Optional[int] = None) -> int:
        """Move held earnings whose window elapsed to `available`."""
        now = _utcnow()
        query = self.db.query(TeacherEarning).filter(
            TeacherEarning.status == EarningStatus.PENDING,
        )
        if teacher_id is not None:
            query = query.filter(TeacherEarning.teacher_id == teacher_id)
        released = 0
        for earning in query.all():
            available_at = _aware(earning.available_at)
            if available_at is None or available_at <= now:
                earning.status = EarningStatus.AVAILABLE
                released += 1
        if released:
            self.db.commit()
        return released

    def _sum_earnings(self, teacher_id: int, status: EarningStatus) -> int:
        return int(
            self.db.query(func.coalesce(func.sum(TeacherEarning.net_amount), 0))
            .filter(
                TeacherEarning.teacher_id == teacher_id,
                TeacherEarning.status == status,
            )
            .scalar()
            or 0
        )

    def _sum_payouts(self, teacher_id: int, statuses) -> int:
        return int(
            self.db.query(func.coalesce(func.sum(Payout.amount), 0))
            .filter(
                Payout.teacher_id == teacher_id,
                Payout.status.in_(statuses),
            )
            .scalar()
            or 0
        )

    def balance(self, teacher_id: int) -> int:
        """Withdrawable amount; may be negative after a refund of paid earnings."""
        self.refresh_earnings(teacher_id)
        available = self._sum_earnings(teacher_id, EarningStatus.AVAILABLE)
        committed = self._sum_payouts(
            teacher_id,
            (PayoutStatus.REQUESTED, PayoutStatus.APPROVED, PayoutStatus.PAID),
        )
        return available - committed

    def summary(self, teacher_id: int) -> dict:
        self.refresh_earnings(teacher_id)
        available = self._sum_earnings(teacher_id, EarningStatus.AVAILABLE)
        paid_out = self._sum_payouts(teacher_id, (PayoutStatus.PAID,))
        reserved = self._sum_payouts(teacher_id, ACTIVE_PAYOUT_STATUSES)

        rows = self.db.query(TeacherEarning).filter(
            TeacherEarning.teacher_id == teacher_id,
            TeacherEarning.status != EarningStatus.REVERSED,
        ).all()
        gross = sum(int(row.amount) for row in rows)
        fee = sum(int(row.platform_fee) for row in rows)
        net = sum(int(row.net_amount) for row in rows)

        return {
            "pending_total": self._sum_earnings(teacher_id, EarningStatus.PENDING),
            "available_total": available,
            "paid_out_total": paid_out,
            "reserved_total": reserved,
            "balance": available - paid_out - reserved,
            "gross_total": gross,
            "platform_fee_total": fee,
            "net_total": net,
            "currency": settings.BILLING_CURRENCY,
        }

    def list_earnings(
        self,
        teacher_id: int,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[TeacherEarning]:
        self.refresh_earnings(teacher_id)
        query = self.db.query(TeacherEarning).filter(TeacherEarning.teacher_id == teacher_id)
        if status:
            query = query.filter(TeacherEarning.status == status)
        return query.order_by(TeacherEarning.id.desc()).limit(limit).all()

    # ----------------------------------------------------------------- payouts
    def request_payout(self, teacher: User, amount: int, note: Optional[str] = None) -> Payout:
        minimum = max(int(settings.MIN_PAYOUT_AMOUNT), 1)
        if amount < minimum:
            raise HTTPException(
                status_code=400,
                detail=f"الحد الأدنى للسحب هو {minimum} {settings.BILLING_CURRENCY}",
            )
        balance = self.balance(teacher.id)
        if amount > balance:
            raise HTTPException(
                status_code=400,
                detail=f"الرصيد المتاح للسحب هو {max(balance, 0)} {settings.BILLING_CURRENCY} فقط",
            )

        payout = Payout(
            teacher_id=teacher.id,
            amount=amount,
            status=PayoutStatus.REQUESTED,
            method="manual",
            note=note,
        )
        self.db.add(payout)
        self.db.commit()
        self.db.refresh(payout)

        admins = self.db.query(User).filter(User.role == "admin").all()
        NotificationService(self.db).create_many(
            [admin.id for admin in admins],
            type=TYPE_PAYOUT,
            title="طلب سحب جديد",
            body=f"طلب المعلم {teacher.full_name or teacher.username} سحب {amount} {settings.BILLING_CURRENCY}.",
            link="/billing",
        )
        return payout

    def list_payouts(
        self,
        teacher_id: Optional[int] = None,
        status: Optional[str] = None,
        limit: int = 200,
    ) -> List[Payout]:
        query = self.db.query(Payout)
        if teacher_id is not None:
            query = query.filter(Payout.teacher_id == teacher_id)
        if status:
            query = query.filter(Payout.status == status)
        return query.order_by(Payout.id.desc()).limit(limit).all()

    def get_payout(self, payout_id: int) -> Optional[Payout]:
        return self.db.query(Payout).filter(Payout.id == payout_id).first()

    def process_payout(
        self,
        payout: Payout,
        admin: User,
        action: str,
        reference: Optional[str] = None,
        note: Optional[str] = None,
    ) -> Payout:
        """Approve, reject or settle a payout request (admin only)."""
        if action == "approve":
            if payout.status != PayoutStatus.REQUESTED:
                raise HTTPException(status_code=400, detail="يمكن اعتماد الطلبات المعلّقة فقط")
            payout.status = PayoutStatus.APPROVED
        elif action == "reject":
            if payout.status not in (PayoutStatus.REQUESTED, PayoutStatus.APPROVED):
                raise HTTPException(status_code=400, detail="لا يمكن رفض هذا الطلب")
            payout.status = PayoutStatus.REJECTED
        elif action == "mark-paid":
            if payout.status not in (PayoutStatus.REQUESTED, PayoutStatus.APPROVED):
                raise HTTPException(status_code=400, detail="لا يمكن تسديد هذا الطلب")
            if not reference:
                raise HTTPException(status_code=400, detail="رقم عملية التحويل مطلوب")
            payout.status = PayoutStatus.PAID
            payout.reference = reference
        else:
            raise HTTPException(status_code=400, detail="إجراء غير معروف")

        if note:
            payout.note = note
        payout.processed_at = _utcnow()
        payout.processed_by = admin.id
        self.db.commit()
        self.db.refresh(payout)

        teacher = self.db.query(User).filter(User.id == payout.teacher_id).first()
        NotificationService(self.db).create(
            user_id=payout.teacher_id,
            type=TYPE_PAYOUT,
            title="تحديث طلب السحب",
            body=f"طلب السحب رقم {payout.id} أصبح: {payout.status}.",
            link="/billing" if teacher and teacher.role == "admin" else "/teacher",
        )
        return payout
