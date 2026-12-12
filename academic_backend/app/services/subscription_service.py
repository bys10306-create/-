"""Subscriptions, invoices, plan limits and monthly usage counters."""
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.billing import (
    UNLIMITED,
    Invoice,
    InvoiceStatus,
    PaymentEvent,
    Plan,
    PlanAudience,
    Subscription,
    SubscriptionStatus,
    UsageCounter,
)
from app.models.course import Course, Enrollment
from app.models.exam_paper import ExamPaper
from app.models.user import User

logger = logging.getLogger(__name__)

MB = 1024 * 1024

# The plan every new account starts on.
FREE_PLAN_CODE = "free_student"
FREE_TEACHER_PLAN_CODE = "free_teacher"

METRIC_LABELS = {
    "courses": "الدورات المنشأة",
    "enrolled_courses": "الدورات المسجَّل بها",
    "students": "الطلاب",
    "storage": "مساحة التخزين (ميغابايت)",
    "ai_generations": "توليدات الذكاء الاصطناعي",
}


DEFAULT_PLANS = [
    {
        "code": FREE_PLAN_CODE,
        "name": "حساب مجاني (طالب)",
        "description": "كل ما يحتاجه الطالب للبدء: دورة واحدة وتجربة توليد الذكاء الاصطناعي.",
        "audience": PlanAudience.STUDENT,
        "price_monthly": 0,
        "duration_days": 36500,
        "is_free": True,
        "sort_order": 10,
        "max_courses": 0,
        "max_enrolled_courses": 1,
        "max_students": 0,
        "max_storage_mb": 100,
        "max_ai_generations_per_month": 5,
    },
    {
        "code": "student_pro",
        "name": "طالب بلس",
        "description": "متابعة غير محدودة للدورات وتوليدات ذكاء اصطناعي أكثر.",
        "audience": PlanAudience.STUDENT,
        "price_monthly": 5000,
        "duration_days": 30,
        "sort_order": 20,
        "max_courses": 0,
        "max_enrolled_courses": UNLIMITED,
        "max_students": 0,
        "max_storage_mb": 500,
        "max_ai_generations_per_month": 100,
    },
    {
        "code": FREE_TEACHER_PLAN_CODE,
        "name": "حساب مجاني (معلم)",
        "description": "للمعلم الذي يجرّب المنصة: دورتان و50 طالباً.",
        "audience": PlanAudience.TEACHER,
        "price_monthly": 0,
        "duration_days": 36500,
        "is_free": True,
        "sort_order": 30,
        "max_courses": 2,
        "max_enrolled_courses": 0,
        "max_students": 50,
        "max_storage_mb": 1024,
        "max_ai_generations_per_month": 30,
    },
    {
        "code": "teacher_pro",
        "name": "معلم احترافي",
        "description": "دورات غير محدودة، طلاب أكثر، ومساحة تخزين أكبر.",
        "audience": PlanAudience.TEACHER,
        "price_monthly": 25000,
        "duration_days": 30,
        "sort_order": 40,
        "max_courses": UNLIMITED,
        "max_enrolled_courses": UNLIMITED,
        "max_students": 500,
        "max_storage_mb": 20480,
        "max_ai_generations_per_month": 1000,
    },
    {
        "code": "school",
        "name": "اشتراك مدرسة (B2B)",
        "description": "مقاعد مفتوحة لكل المعلمين والطلاب مع دعم مخصص.",
        "audience": PlanAudience.SCHOOL,
        "price_monthly": 150000,
        "duration_days": 30,
        "sort_order": 50,
        "max_courses": UNLIMITED,
        "max_enrolled_courses": UNLIMITED,
        "max_students": UNLIMITED,
        "max_storage_mb": 204800,
        "max_ai_generations_per_month": UNLIMITED,
    },
    {
        "code": "parent_free",
        "name": "ولي الأمر",
        "description": "متابعة تقارير الأبناء مجاناً بعد ربط الحساب.",
        "audience": PlanAudience.PARENT,
        "price_monthly": 0,
        "duration_days": 36500,
        "is_free": True,
        "sort_order": 60,
        "max_courses": 0,
        "max_enrolled_courses": UNLIMITED,
        "max_students": UNLIMITED,
        "max_storage_mb": 0,
        "max_ai_generations_per_month": 0,
    },
]


def current_period(now: Optional[datetime] = None) -> str:
    """Billing period key, e.g. `2026-09`."""
    moment = now or datetime.now(timezone.utc)
    return f"{moment.year:04d}-{moment.month:02d}"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _as_aware(value: Optional[datetime]) -> Optional[datetime]:
    """SQLite drops timezone info; treat naive timestamps as UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


@dataclass
class Entitlement:
    """Result of a single limit check."""

    key: str
    allowed: bool
    used: int
    limit: int
    message: str = ""

    @property
    def unlimited(self) -> bool:
        return self.limit == UNLIMITED

    @property
    def remaining(self) -> int:
        if self.unlimited:
            return -1
        return max(self.limit - self.used, 0)


class SubscriptionService:
    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------ plans
    def seed_plans(self) -> int:
        """Insert the built-in plans when missing. Safe to call repeatedly."""
        created = 0
        for spec in DEFAULT_PLANS:
            existing = self.db.query(Plan).filter(Plan.code == spec["code"]).first()
            if existing:
                continue
            payload = dict(spec)
            payload.setdefault("currency", settings.BILLING_CURRENCY)
            self.db.add(Plan(**payload))
            created += 1
        if created:
            self.db.commit()
        return created

    def list_plans(self, audience: Optional[str] = None) -> List[Plan]:
        query = self.db.query(Plan).filter(Plan.is_active.is_(True))
        if audience:
            query = query.filter(Plan.audience == audience)
        return query.order_by(Plan.sort_order, Plan.id).all()

    def get_plan_by_code(self, code: str) -> Optional[Plan]:
        return self.db.query(Plan).filter(Plan.code == code, Plan.is_active.is_(True)).first()

    def default_plan_for(self, user: User) -> Plan:
        """Free plan matching the user role, created on demand."""
        # `role` is a str-backed enum, so `str(role)` would yield
        # "UserRole.TEACHER" instead of "teacher".
        role = getattr(user.role, "value", user.role)
        code = {
            "teacher": FREE_TEACHER_PLAN_CODE,
            "parent": "parent_free",
        }.get(role, FREE_PLAN_CODE)
        self.seed_plans()
        plan = self.get_plan_by_code(code)
        if plan is None:
            plan = self.get_plan_by_code(FREE_PLAN_CODE)
        if plan is None:
            # Last resort so a fresh database is never left without entitlements.
            plan = Plan(
                code=f"fallback_{role}",
                name="خطة افتراضية",
                audience=role,
                price_monthly=0,
                is_free=True,
                max_courses=UNLIMITED,
                max_enrolled_courses=UNLIMITED,
                max_students=UNLIMITED,
                max_storage_mb=1024,
                max_ai_generations_per_month=10,
            )
            self.db.add(plan)
            self.db.commit()
            self.db.refresh(plan)
        return plan

    # ---------------------------------------------------------- subscriptions
    def get_active_subscription(self, user_id: int, now: Optional[datetime] = None) -> Optional[Subscription]:
        """Best active subscription, expiring stale ones when they are read.

        Rows are ranked in Python rather than with `NULLS LAST` so the same
        query works on SQLite and PostgreSQL.
        """
        moment = now or _utcnow()
        candidates = self.db.query(Subscription).filter(
            Subscription.user_id == user_id,
            Subscription.status == SubscriptionStatus.ACTIVE,
        ).order_by(Subscription.id.desc()).all()

        active = [item for item in candidates if not self._is_expired(item, moment)]
        for stale in [item for item in candidates if self._is_expired(item, moment)]:
            stale.status = SubscriptionStatus.EXPIRED
        if len(candidates) != len(active):
            self.db.commit()

        if not active:
            return None
        return max(active, key=lambda item: _as_aware(item.expires_at) or _EPOCH)

    def _is_expired(self, subscription: Subscription, now: datetime) -> bool:
        expires_at = _as_aware(subscription.expires_at)
        return bool(expires_at and expires_at <= now)

    def effective_plan(self, user: User) -> tuple:
        """Return `(plan, subscription)` for a user; falls back to the free plan."""
        subscription = self.get_active_subscription(user.id)
        if subscription:
            return subscription.plan, subscription
        return self.default_plan_for(user), None

    def create_subscription(
        self,
        user: User,
        plan: Plan,
        seats: int = 1,
        provider: str = "manual",
    ) -> Subscription:
        subscription = Subscription(
            user_id=user.id,
            plan_id=plan.id,
            status=SubscriptionStatus.PENDING,
            seats=seats,
            provider=provider,
            auto_renew=True,
        )
        self.db.add(subscription)
        self.db.commit()
        self.db.refresh(subscription)
        return subscription

    def activate_subscription(
        self,
        subscription: Subscription,
        now: Optional[datetime] = None,
        extend_days: Optional[int] = None,
    ) -> Subscription:
        """Start or extend the paid period and mark the subscription active."""
        moment = now or _utcnow()
        current_expiry = _as_aware(subscription.expires_at)
        # Renewing before expiry stacks the new period on top of the old one.
        base = current_expiry if current_expiry and current_expiry > moment else moment
        days = extend_days if extend_days is not None else subscription.plan.duration_days
        subscription.status = SubscriptionStatus.ACTIVE
        subscription.starts_at = subscription.starts_at or moment
        subscription.expires_at = base + timedelta(days=max(days, 1))
        subscription.auto_renew = True
        self.db.commit()
        self.db.refresh(subscription)
        return subscription

    def cancel_subscription(self, subscription: Subscription, now: Optional[datetime] = None) -> Subscription:
        moment = now or _utcnow()
        if subscription.status == SubscriptionStatus.ACTIVE and subscription.expires_at:
            # Paid time is honoured: it simply stops renewing.
            if _as_aware(subscription.expires_at) <= moment:
                subscription.status = SubscriptionStatus.CANCELED
        else:
            subscription.status = SubscriptionStatus.CANCELED
        subscription.auto_renew = False
        self.db.commit()
        self.db.refresh(subscription)
        return subscription

    def list_subscriptions(self, user_id: int) -> List[Subscription]:
        return self.db.query(Subscription).filter(
            Subscription.user_id == user_id,
        ).order_by(Subscription.id.desc()).all()

    # --------------------------------------------------------------- invoices
    def create_invoice(self, user: User, plan: Plan) -> Invoice:
        invoice = Invoice(
            number=self._next_invoice_number(),
            user_id=user.id,
            plan_id=plan.id,
            amount=plan.price_monthly,
            currency=plan.currency or settings.BILLING_CURRENCY,
            status=InvoiceStatus.PENDING,
            provider=settings.PAYMENT_PROVIDER,
        )
        self.db.add(invoice)
        self.db.commit()
        self.db.refresh(invoice)
        return invoice

    def create_custom_invoice(
        self,
        user: User,
        amount: int,
        currency: Optional[str] = None,
    ) -> Invoice:
        """Invoice not tied to a plan (used by the course marketplace)."""
        invoice = Invoice(
            number=self._next_invoice_number(),
            user_id=user.id,
            amount=int(amount),
            currency=currency or settings.BILLING_CURRENCY,
            status=InvoiceStatus.PENDING,
            provider=settings.PAYMENT_PROVIDER,
        )
        self.db.add(invoice)
        self.db.commit()
        self.db.refresh(invoice)
        return invoice

    def _next_invoice_number(self) -> str:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
        suffix = uuid.uuid4().hex[:6].upper()
        return f"INV-{stamp}-{suffix}"

    def list_invoices(self, user_id: Optional[int] = None) -> List[Invoice]:
        query = self.db.query(Invoice)
        if user_id is not None:
            query = query.filter(Invoice.user_id == user_id)
        return query.order_by(Invoice.id.desc()).all()

    def get_invoice(self, invoice_id: int) -> Optional[Invoice]:
        return self.db.query(Invoice).filter(Invoice.id == invoice_id).first()

    def get_invoice_by_number(self, number: str) -> Optional[Invoice]:
        return self.db.query(Invoice).filter(Invoice.number == number).first()

    def mark_invoice_paid(
        self,
        invoice: Invoice,
        provider: Optional[str] = None,
        provider_ref: Optional[str] = None,
        payment_method: Optional[str] = None,
    ) -> Invoice:
        now = _utcnow()
        invoice.status = InvoiceStatus.PAID
        invoice.paid_at = now
        invoice.payment_method = payment_method or invoice.payment_method
        if provider:
            invoice.provider = provider
        if provider_ref:
            invoice.provider_ref = provider_ref
        if invoice.subscription is not None:
            self.activate_subscription(invoice.subscription, now=now)
            invoice.period_start = _as_aware(invoice.subscription.starts_at)
            invoice.period_end = _as_aware(invoice.subscription.expires_at)
        self.db.commit()
        self.db.refresh(invoice)
        return invoice

    def log_event(
        self,
        provider: str,
        event_type: str,
        accepted: bool,
        payload: str,
        external_id: Optional[str] = None,
        invoice: Optional[Invoice] = None,
    ) -> PaymentEvent:
        event = PaymentEvent(
            provider=provider,
            event_type=event_type,
            external_id=external_id,
            invoice_id=invoice.id if invoice else None,
            payload=payload[:8000],
            accepted=accepted,
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    # ------------------------------------------------------------------ usage
    def get_usage(self, user_id: int, period: Optional[str] = None) -> UsageCounter:
        key = period or current_period()
        counter = self.db.query(UsageCounter).filter(
            UsageCounter.user_id == user_id,
            UsageCounter.period == key,
        ).first()
        if counter is None:
            counter = UsageCounter(user_id=user_id, period=key, ai_generations=0, storage_bytes=0)
            self.db.add(counter)
            self.db.commit()
            self.db.refresh(counter)
        return counter

    def consume_ai_generation(self, user_id: int, amount: int = 1) -> UsageCounter:
        counter = self.get_usage(user_id)
        counter.ai_generations = max(counter.ai_generations + amount, 0)
        self.db.commit()
        self.db.refresh(counter)
        return counter

    def add_storage(self, user_id: int, delta_bytes: int) -> UsageCounter:
        counter = self.get_usage(user_id)
        counter.storage_bytes = max(counter.storage_bytes + int(delta_bytes), 0)
        self.db.commit()
        self.db.refresh(counter)
        return counter

    def _count_courses(self, user: User) -> int:
        return self.db.query(func.count(Course.id)).filter(Course.instructor_id == user.id).scalar() or 0

    def _count_enrollments(self, user_id: int) -> int:
        return self.db.query(func.count(Enrollment.id)).filter(Enrollment.student_id == user_id).scalar() or 0

    def _count_students(self, user: User) -> int:
        return (
            self.db.query(func.count(func.distinct(Enrollment.student_id)))
            .join(Course, Course.id == Enrollment.course_id)
            .filter(Course.instructor_id == user.id)
            .scalar()
            or 0
        )

    def storage_bytes(self, user_id: int) -> int:
        """Total tracked storage: uploaded media counter + stored paper files."""
        return self._storage_bytes(user_id)

    def _storage_bytes(self, user_id: int) -> int:
        counter = self.get_usage(user_id)
        papers_bytes = (
            self.db.query(func.coalesce(func.sum(ExamPaper.file_size), 0))
            .filter(ExamPaper.owner_id == user_id)
            .scalar()
            or 0
        )
        # Uploaded videos are not tracked per file size, so the counter holds them.
        return int(counter.storage_bytes) + int(papers_bytes)

    def usage_metrics(self, user: User, plan: Optional[Plan] = None) -> List[dict]:
        plan = plan or self.effective_plan(user)[0]
        counter = self.get_usage(user.id)
        storage_mb = int(self.storage_bytes(user.id) / MB)
        return [
            self._metric("courses", plan.max_courses, self._count_courses(user)),
            self._metric("enrolled_courses", plan.max_enrolled_courses, self._count_enrollments(user.id)),
            self._metric("students", plan.max_students, self._count_students(user)),
            self._metric("storage", plan.max_storage_mb, storage_mb),
            self._metric("ai_generations", plan.max_ai_generations_per_month, counter.ai_generations),
        ]

    @staticmethod
    def _metric(key: str, limit: int, used: int) -> dict:
        unlimited = limit == UNLIMITED
        return {
            "key": key,
            "label": METRIC_LABELS.get(key, key),
            "used": used,
            "limit": limit,
            "remaining": -1 if unlimited else max(limit - used, 0),
            "unlimited": unlimited,
        }

    def _limit_for(self, user: User, key: str) -> int:
        plan, _ = self.effective_plan(user)
        return {
            "courses": plan.max_courses,
            "enrolled_courses": plan.max_enrolled_courses,
            "students": plan.max_students,
            "storage_mb": plan.max_storage_mb,
            "ai_generations": plan.max_ai_generations_per_month,
        }.get(key, UNLIMITED)

    def _used_for(self, user: User, key: str) -> int:
        plan, _ = self.effective_plan(user)
        if key == "storage_mb":
            return int(self.storage_bytes(user.id) / MB)
        if key == "ai_generations":
            return self.get_usage(user.id).ai_generations
        return {
            "courses": self._count_courses(user),
            "enrolled_courses": self._count_enrollments(user.id),
            "students": self._count_students(user),
        }.get(key, 0)

    def check(self, user: User, key: str) -> Entitlement:
        limit = self._limit_for(user, key)
        used = self._used_for(user, key)
        unlimited = limit == UNLIMITED
        allowed = unlimited or used < limit
        label = METRIC_LABELS.get(key, key)
        message = "" if allowed else (
            f"وصلت إلى الحد الأقصى في خطة «{self.effective_plan(user)[0].name}» "
            f"({label}: {used}/{limit}). قم بالترقية لمتابعة الاستخدام."
        )
        return Entitlement(key=key, allowed=allowed, used=used, limit=limit, message=message)

    def enforce(self, user: User, key: str) -> Entitlement:
        """Check a limit and raise 402 Payment Required when it is exhausted."""
        entitlement = self.check(user, key)
        if not entitlement.allowed:
            raise HTTPException(status_code=402, detail=entitlement.message)
        return entitlement

    def ensure_storage_available(self, user: User, extra_bytes: int) -> None:
        limit_mb = self._limit_for(user, "storage_mb")
        if limit_mb == UNLIMITED:
            return
        used_mb = int(self.storage_bytes(user.id) / MB)
        extra_mb = int(extra_bytes / MB) + (1 if extra_bytes % MB else 0)
        if used_mb + extra_mb > limit_mb:
            raise HTTPException(
                status_code=402,
                detail=(
                    f"مساحة التخزين ممتلئة ({used_mb}/{limit_mb} ميغابايت). "
                    "قم بالترقية أو احذف ملفات قديمة."
                ),
            )

    def summary(self) -> Dict[str, object]:
        active = self.db.query(func.count(Subscription.id)).filter(
            Subscription.status == SubscriptionStatus.ACTIVE,
        ).scalar() or 0
        paid = self.db.query(func.count(Invoice.id)).filter(
            Invoice.status == InvoiceStatus.PAID,
        ).scalar() or 0
        pending = self.db.query(func.count(Invoice.id)).filter(
            Invoice.status == InvoiceStatus.PENDING,
        ).scalar() or 0
        revenue = self.db.query(func.coalesce(func.sum(Invoice.amount), 0)).filter(
            Invoice.status == InvoiceStatus.PAID,
        ).scalar() or 0
        rows = (
            self.db.query(Plan.code, func.count(Subscription.id))
            .join(Subscription, Subscription.plan_id == Plan.id)
            .group_by(Plan.code)
            .all()
        )
        return {
            "active_subscriptions": active,
            "paid_invoices": paid,
            "pending_invoices": pending,
            "revenue_total": int(revenue),
            "currency": settings.BILLING_CURRENCY,
            "subscriptions_by_plan": {code: count for code, count in rows},
        }
