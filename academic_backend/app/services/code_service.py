"""Activation codes: generation (admin) and redemption (students).

Codes are stored as SHA-256 hashes; the plaintext exists only in the response
that generates the batch. Redemption delegates the actual entitlement to the
existing subscription and marketplace services.
"""
import hashlib
import secrets
import time
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.activation import ActivationCode, CodeKind, CodeRedemption, CodeStatus
from app.models.billing import Plan
from app.models.course import Course, Enrollment
from app.models.marketplace import CoursePurchase, PurchaseStatus
from app.models.user import User
from app.schemas.activation import CodeBatchRequest
from app.services.marketplace_service import MarketplaceService
from app.services.notification_service import (
    NotificationService,
    TYPE_MARKETPLACE,
    TYPE_SUBSCRIPTION,
)
from app.services.subscription_service import SubscriptionService

# Excludes look-alikes (0/O, 1/I) to keep printed cards readable.
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_GROUPS = 4
CODE_GROUP_SIZE = 4

# Brute-force guard: a code has ~79 bits, but a broken script should not hammer
# the endpoint. Kept in memory; a multi-worker deployment just gets N buckets.
_FAILURES: dict = {}
MAX_FAILURES_PER_HOUR = 10


def normalize_code(raw: Optional[str]) -> str:
    return "".join(ch for ch in (raw or "").upper() if ch.isalnum())


def hash_code(raw: Optional[str]) -> str:
    return hashlib.sha256(normalize_code(raw).encode("utf-8")).hexdigest()


def generate_code_text() -> str:
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_GROUPS * CODE_GROUP_SIZE))
    return "-".join(raw[index:index + CODE_GROUP_SIZE] for index in range(0, len(raw), CODE_GROUP_SIZE))


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: Optional[datetime]) -> Optional[datetime]:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


class CodeService:
    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------ generation
    def create_batch(self, admin: User, data: CodeBatchRequest) -> Tuple[List[str], List[ActivationCode]]:
        plan: Optional[Plan] = None
        course: Optional[Course] = None
        if data.kind == CodeKind.PLAN.value:
            if not data.plan_id:
                raise HTTPException(status_code=400, detail="plan_id مطلوب لكروت الخطط")
            plan = self.db.query(Plan).filter(Plan.id == data.plan_id).first()
            if plan is None:
                raise HTTPException(status_code=404, detail="Plan not found")
        else:
            if not data.course_id:
                raise HTTPException(status_code=400, detail="course_id مطلوب لكروت الدورات")
            course = self.db.query(Course).filter(Course.id == data.course_id).first()
            if course is None:
                raise HTTPException(status_code=404, detail="Course not found")

        batch_label = data.batch_label or (
            f"BATCH-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(3).upper()}"
        )
        plaintext: List[str] = []
        created: List[ActivationCode] = []
        for _ in range(data.count):
            text = generate_code_text()
            code = ActivationCode(
                code_hash=hash_code(text),
                code_last4=normalize_code(text)[-4:],
                kind=data.kind,
                plan_id=plan.id if plan else None,
                course_id=course.id if course else None,
                face_value=data.face_value or (plan.price_monthly if plan else (course.price or 0)),
                duration_days=data.duration_days,
                batch_label=batch_label,
                max_uses=data.max_uses,
                used_count=0,
                status=CodeStatus.ACTIVE,
                expires_at=data.expires_at,
                created_by=admin.id,
            )
            self.db.add(code)
            plaintext.append(text)
            created.append(code)
        self.db.commit()
        for code in created:
            self.db.refresh(code)
        return plaintext, created

    def list_codes(
        self,
        status: Optional[str] = None,
        batch_label: Optional[str] = None,
        kind: Optional[str] = None,
        limit: int = 500,
    ) -> List[ActivationCode]:
        query = self.db.query(ActivationCode)
        if status:
            query = query.filter(ActivationCode.status == status)
        if batch_label:
            query = query.filter(ActivationCode.batch_label == batch_label)
        if kind:
            query = query.filter(ActivationCode.kind == kind)
        return query.order_by(ActivationCode.id.desc()).limit(limit).all()

    def get_code(self, code_id: int) -> Optional[ActivationCode]:
        return self.db.query(ActivationCode).filter(ActivationCode.id == code_id).first()

    def disable(self, code: ActivationCode) -> ActivationCode:
        code.status = CodeStatus.DISABLED
        self.db.commit()
        self.db.refresh(code)
        return code

    # -------------------------------------------------------------- redeeming
    def _check_rate_limit(self, user_id: int) -> None:
        now = time.time()
        bucket = [stamp for stamp in _FAILURES.get(user_id, []) if now - stamp < 3600]
        _FAILURES[user_id] = bucket
        if len(bucket) >= MAX_FAILURES_PER_HOUR:
            raise HTTPException(status_code=429, detail="محاولات كثيرة خاطئة. حاول بعد قليل.")

    def _register_failure(self, user_id: int) -> None:
        _FAILURES.setdefault(user_id, []).append(time.time())

    def _fail(self, user_id: int, message: str, status_code: int = 400):
        self._register_failure(user_id)
        raise HTTPException(status_code=status_code, detail=message)

    def redeem(self, user: User, raw_code: str) -> dict:
        self._check_rate_limit(user.id)
        code = (
            self.db.query(ActivationCode)
            .filter(ActivationCode.code_hash == hash_code(raw_code))
            .with_for_update()
            .first()
        )
        if code is None:
            self._fail(user.id, "الكود غير صحيح")

        if code.status == CodeStatus.DISABLED:
            self._fail(user.id, "هذا الكود معطّل")
        if code.status == CodeStatus.EXHAUSTED or code.used_count >= code.max_uses:
            self._fail(user.id, "تم استخدام هذا الكود بالكامل")
        expires_at = _aware(code.expires_at)
        if expires_at is not None and expires_at <= _utcnow():
            self._fail(user.id, "انتهت صلاحية هذا الكود")

        already = self.db.query(CodeRedemption).filter(
            CodeRedemption.code_id == code.id,
            CodeRedemption.user_id == user.id,
        ).first()
        if already is not None:
            self._fail(user.id, "لقد استخدمت هذا الكود سابقاً")

        subs = SubscriptionService(self.db)
        redemption = CodeRedemption(code_id=code.id, user_id=user.id)

        if code.kind == CodeKind.PLAN.value:
            plan = code.plan
            if plan is None or not plan.is_active:
                self._fail(user.id, "الخطة المرتبطة بهذا الكود غير متاحة")
            subscription = subs.create_subscription(user, plan, provider="code")
            subs.activate_subscription(subscription, extend_days=code.duration_days)
            invoice = subs.create_custom_invoice(user, code.face_value or plan.price_monthly)
            subs.mark_invoice_paid(
                invoice,
                provider="code",
                provider_ref=f"CODE-{code.id}",
                payment_method="activation_code",
            )
            redemption.subscription_id = subscription.id
            message = f"تم تفعيل خطة «{plan.name}»"
            notification_type = TYPE_SUBSCRIPTION
        else:
            course = code.course
            if course is None:
                self._fail(user.id, "الدورة المرتبطة بهذا الكود غير متاحة")
            if course.instructor_id == user.id:
                self._fail(user.id, "أنت مالك هذه الدورة")

            marketplace = MarketplaceService(self.db)
            purchase = marketplace.get_purchase(course.id, user.id)
            if purchase is not None and purchase.status == PurchaseStatus.PAID:
                self._fail(user.id, "أنت تملك هذه الدورة بالفعل")

            amount = code.face_value or course.price or 0
            invoice = subs.create_custom_invoice(user, amount)
            if purchase is None:
                purchase = CoursePurchase(
                    course_id=course.id,
                    student_id=user.id,
                    invoice_id=invoice.id,
                    amount=amount,
                    currency=invoice.currency,
                    status=PurchaseStatus.PENDING,
                )
                self.db.add(purchase)
            else:
                purchase.invoice_id = invoice.id
                purchase.amount = amount
                purchase.currency = invoice.currency
                purchase.status = PurchaseStatus.PENDING
                purchase.paid_at = None
            self.db.commit()
            self.db.refresh(purchase)

            subs.mark_invoice_paid(
                invoice,
                provider="code",
                provider_ref=f"CODE-{code.id}",
                payment_method="activation_code",
            )
            marketplace.fulfill_invoice(invoice)
            enrollment = self.db.query(Enrollment).filter(
                Enrollment.course_id == course.id,
                Enrollment.student_id == user.id,
            ).first()
            redemption.course_purchase_id = purchase.id
            redemption.enrollment_id = enrollment.id if enrollment else None
            message = f"تم تفعيل دورة «{course.title}»"
            notification_type = TYPE_MARKETPLACE

        code.used_count += 1
        if code.used_count >= code.max_uses:
            code.status = CodeStatus.EXHAUSTED
        self.db.add(redemption)
        self.db.commit()
        self.db.refresh(redemption)

        NotificationService(self.db).create(
            user_id=user.id,
            type=notification_type,
            title="تم تفعيل الكود",
            body=message,
            link="/billing",
        )
        return {
            "kind": code.kind,
            "message": message,
            "subscription_id": redemption.subscription_id,
            "course_id": code.course_id,
            "enrollment_id": redemption.enrollment_id,
        }
