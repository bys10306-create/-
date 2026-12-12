import json
import logging
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.routers.auth import get_current_user
from app.core.database import get_db
from app.models.billing import InvoiceStatus, Subscription
from app.models.user import User
from app.schemas.billing import (
    AdminSubscriptionResponse,
    BillingSummaryResponse,
    CheckoutResponse,
    ConfirmInvoiceRequest,
    CurrentPlanResponse,
    ExtendSubscriptionRequest,
    InvoiceResponse,
    PlanResponse,
    SubscribeRequest,
    SubscriptionResponse,
    UsageSummary,
    WebhookResponse,
)
from app.schemas.marketplace import (
    PayoutDecisionRequest,
    PayoutResponse,
)
from app.services.marketplace_service import MarketplaceService
from app.services.payment_gateway import WebhookSignatureError, get_gateway
from app.services.subscription_service import SubscriptionService, current_period
from app.services.notification_service import NotificationService, TYPE_SUBSCRIPTION

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/billing", tags=["Billing"])


def _require_auth(current_user: Optional[User]) -> User:
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user


def _require_admin(current_user: Optional[User]) -> User:
    user = _require_auth(current_user)
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


def _aware(value: Optional[datetime]) -> Optional[datetime]:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _usage_summary(service: SubscriptionService, user: User) -> UsageSummary:
    return UsageSummary(
        period=current_period(),
        metrics=service.usage_metrics(user),
        ai_generations=service.get_usage(user.id).ai_generations,
        storage_bytes=service.storage_bytes(user.id),
    )


def _current_plan_payload(service: SubscriptionService, user: User) -> CurrentPlanResponse:
    plan, subscription = service.effective_plan(user)
    days_remaining = None
    if subscription and subscription.expires_at:
        expires_at = _aware(subscription.expires_at)
        days_remaining = max((expires_at - datetime.now(timezone.utc)).days, 0)

    return CurrentPlanResponse(
        plan=PlanResponse.model_validate(plan),
        subscription=SubscriptionResponse.model_validate(subscription) if subscription else None,
        usage=_usage_summary(service, user),
        days_remaining=days_remaining,
        can_create_course=service.check(user, "courses").allowed,
        can_generate_ai=service.check(user, "ai_generations").allowed,
    )


def _admin_payload(db: Session, subscription: Subscription) -> AdminSubscriptionResponse:
    user = db.query(User).filter(User.id == subscription.user_id).first()
    return AdminSubscriptionResponse(
        id=subscription.id,
        user_id=subscription.user_id,
        username=user.username if user else None,
        plan_code=subscription.plan.code,
        plan_name=subscription.plan.name,
        status=subscription.status,
        starts_at=_aware(subscription.starts_at),
        expires_at=_aware(subscription.expires_at),
        auto_renew=subscription.auto_renew,
        seats=subscription.seats,
        provider=subscription.provider,
        created_at=subscription.created_at,
    )


@router.get("/plans", response_model=List[PlanResponse])
async def list_plans(
    audience: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Public list of the active plans, optionally filtered by audience."""
    service = SubscriptionService(db)
    service.seed_plans()
    return [PlanResponse.model_validate(plan) for plan in service.list_plans(audience)]


@router.get("/subscription", response_model=CurrentPlanResponse)
async def get_my_subscription(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Current plan, limits and monthly usage of the signed-in user."""
    user = _require_auth(current_user)
    return _current_plan_payload(SubscriptionService(db), user)


@router.get("/usage", response_model=UsageSummary)
async def get_my_usage(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Usage counters and plan limits for the current billing period."""
    user = _require_auth(current_user)
    return _usage_summary(SubscriptionService(db), user)


@router.post("/subscribe", response_model=CheckoutResponse)
async def subscribe(
    data: SubscribeRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Start a subscription: creates a pending invoice and returns payment info."""
    user = _require_auth(current_user)
    service = SubscriptionService(db)
    plan = service.get_plan_by_code(data.plan_code)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")

    subscription = service.create_subscription(user, plan, seats=data.seats)
    invoice = service.create_invoice(user, plan)
    invoice.subscription_id = subscription.id
    invoice.payment_method = data.payment_method
    db.commit()
    db.refresh(invoice)

    checkout = get_gateway().create_checkout(invoice, plan)
    return CheckoutResponse(
        invoice=InvoiceResponse.model_validate(invoice),
        subscription=SubscriptionResponse.model_validate(subscription),
        checkout_url=checkout.url,
        instructions=checkout.instructions,
    )


@router.get("/invoices", response_model=List[InvoiceResponse])
async def list_my_invoices(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Invoice history of the signed-in user."""
    user = _require_auth(current_user)
    service = SubscriptionService(db)
    return [InvoiceResponse.model_validate(item) for item in service.list_invoices(user.id)]


@router.post("/subscription/cancel", response_model=CurrentPlanResponse)
async def cancel_my_subscription(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Stop auto-renewal; already paid time stays usable until it expires."""
    user = _require_auth(current_user)
    service = SubscriptionService(db)
    _, subscription = service.effective_plan(user)
    if subscription is None:
        raise HTTPException(status_code=404, detail="No active subscription to cancel")
    service.cancel_subscription(subscription)
    return _current_plan_payload(service, user)


# --------------------------------------------------------------------- admin
@router.get("/admin/summary", response_model=BillingSummaryResponse)
async def admin_summary(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revenue and subscription counters for the admin dashboard."""
    _require_admin(current_user)
    return BillingSummaryResponse(**SubscriptionService(db).summary())


@router.get("/admin/subscriptions", response_model=List[AdminSubscriptionResponse])
async def admin_list_subscriptions(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """All subscriptions with their plan and user (admin only)."""
    _require_admin(current_user)
    rows = db.query(Subscription).order_by(Subscription.id.desc()).all()
    return [_admin_payload(db, row) for row in rows]


@router.get("/admin/invoices", response_model=List[InvoiceResponse])
async def admin_list_invoices(
    status: Optional[str] = None,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """All invoices, optionally filtered by status (admin only)."""
    _require_admin(current_user)
    service = SubscriptionService(db)
    invoices = service.list_invoices()
    if status:
        invoices = [item for item in invoices if item.status == status]
    return [InvoiceResponse.model_validate(item) for item in invoices]


@router.post("/admin/invoices/{invoice_id}/confirm", response_model=InvoiceResponse)
async def admin_confirm_invoice(
    invoice_id: int,
    data: ConfirmInvoiceRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Confirm a manual transfer and activate the subscription (or course purchase)."""
    _require_admin(current_user)
    service = SubscriptionService(db)
    invoice = service.get_invoice(invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if invoice.status == InvoiceStatus.PAID:
        # Idempotent: a retried confirmation still completes a pending purchase.
        MarketplaceService(db).fulfill_invoice(invoice)
        return InvoiceResponse.model_validate(invoice)

    invoice = service.mark_invoice_paid(
        invoice,
        provider_ref=data.provider_ref,
        payment_method=data.payment_method or "manual_transfer",
    )
    MarketplaceService(db).fulfill_invoice(invoice)
    service.log_event(
        provider=invoice.provider,
        event_type="invoice.confirmed",
        accepted=True,
        payload=json.dumps({"by": current_user.id, "note": data.notes}, ensure_ascii=False),
        external_id=data.provider_ref,
        invoice=invoice,
    )
    if invoice.subscription is not None:
        NotificationService(db).create(
            user_id=invoice.user_id,
            type=TYPE_SUBSCRIPTION,
            title="تم تفعيل اشتراكك",
            body=(
                f"تم تأكيد الفاتورة {invoice.number} وتفعيل خطة "
                f"«{invoice.plan.name if invoice.plan else 'الاشتراك'}»."
            ),
            link="/billing",
        )
    return InvoiceResponse.model_validate(invoice)


@router.post("/admin/invoices/{invoice_id}/refund", response_model=InvoiceResponse)
async def admin_refund_invoice(
    invoice_id: int,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Refund a paid course purchase and reverse the teacher earning."""
    admin = _require_admin(current_user)
    service = SubscriptionService(db)
    invoice = service.get_invoice(invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    MarketplaceService(db).refund_invoice(invoice)
    service.log_event(
        provider=invoice.provider,
        event_type="invoice.refunded",
        accepted=True,
        payload=json.dumps({"by": admin.id}, ensure_ascii=False),
        invoice=invoice,
    )
    return InvoiceResponse.model_validate(invoice)


@router.get("/admin/payouts", response_model=List[PayoutResponse])
async def admin_list_payouts(
    status: Optional[str] = None,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """All teacher payout requests, optionally filtered by status (admin only)."""
    _require_admin(current_user)
    return [
        PayoutResponse.model_validate(row)
        for row in MarketplaceService(db).list_payouts(status=status)
    ]


def _process_payout(db: Session, payout_id: int, admin: User, action: str, data: PayoutDecisionRequest) -> PayoutResponse:
    marketplace = MarketplaceService(db)
    payout = marketplace.get_payout(payout_id)
    if payout is None:
        raise HTTPException(status_code=404, detail="Payout not found")
    payout = marketplace.process_payout(
        payout,
        admin,
        action,
        reference=data.reference,
        note=data.note,
    )
    return PayoutResponse.model_validate(payout)


@router.post("/admin/payouts/{payout_id}/approve", response_model=PayoutResponse)
async def admin_approve_payout(
    payout_id: int,
    data: PayoutDecisionRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    admin = _require_admin(current_user)
    return _process_payout(db, payout_id, admin, "approve", data)


@router.post("/admin/payouts/{payout_id}/reject", response_model=PayoutResponse)
async def admin_reject_payout(
    payout_id: int,
    data: PayoutDecisionRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    admin = _require_admin(current_user)
    return _process_payout(db, payout_id, admin, "reject", data)


@router.post("/admin/payouts/{payout_id}/mark-paid", response_model=PayoutResponse)
async def admin_mark_payout_paid(
    payout_id: int,
    data: PayoutDecisionRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    admin = _require_admin(current_user)
    return _process_payout(db, payout_id, admin, "mark-paid", data)


@router.post("/admin/subscriptions/{subscription_id}/extend", response_model=AdminSubscriptionResponse)
async def admin_extend_subscription(
    subscription_id: int,
    data: ExtendSubscriptionRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Grant extra days (B2B deals, promotions, compensation)."""
    _require_admin(current_user)
    service = SubscriptionService(db)
    subscription = db.query(Subscription).filter(Subscription.id == subscription_id).first()
    if subscription is None:
        raise HTTPException(status_code=404, detail="Subscription not found")

    service.activate_subscription(subscription, extend_days=data.days)
    if data.notes:
        subscription.notes = data.notes
        db.commit()
    return _admin_payload(db, subscription)


# ------------------------------------------------------------------- webhook
@router.post("/webhook", response_model=WebhookResponse)
async def payment_webhook(
    request: Request,
    x_signature: Optional[str] = Header(None),
    x_timestamp: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Signed gateway callback. Requires BILLING_WEBHOOK_SECRET to be set."""
    service = SubscriptionService(db)
    body = await request.body()
    headers = {"X-Signature": x_signature or "", "X-Timestamp": x_timestamp or ""}
    gateway = get_gateway()

    try:
        event = gateway.parse_event(body, headers)
    except WebhookSignatureError as error:
        service.log_event(
            provider=gateway.name,
            event_type="webhook.rejected",
            accepted=False,
            payload=str(error),
        )
        logger.warning("Rejected billing webhook: %s", error)
        raise HTTPException(status_code=400, detail=str(error))

    invoice = service.get_invoice_by_number(event.invoice_number) if event.invoice_number else None
    if invoice is None:
        service.log_event(
            provider=gateway.name,
            event_type=event.event_type,
            accepted=False,
            payload=json.dumps(event.payload, ensure_ascii=False),
            external_id=event.external_id,
        )
        raise HTTPException(status_code=404, detail="Invoice not found for this event")

    if event.event_type in {"invoice.paid", "payment.succeeded"}:
        if invoice.status != InvoiceStatus.PAID:
            service.mark_invoice_paid(
                invoice,
                provider=gateway.name,
                provider_ref=event.external_id,
                payment_method="gateway",
            )
        # Idempotent: a retried callback never duplicates enrollment or earnings.
        MarketplaceService(db).fulfill_invoice(invoice)
    elif event.event_type in {"invoice.failed", "payment.failed"}:
        invoice.status = InvoiceStatus.FAILED
        db.commit()

    service.log_event(
        provider=gateway.name,
        event_type=event.event_type,
        accepted=True,
        payload=json.dumps(event.payload, ensure_ascii=False),
        external_id=event.external_id,
        invoice=invoice,
    )
    return WebhookResponse(
        accepted=True,
        event=event.event_type,
        invoice_number=invoice.number,
        detail=f"Invoice {invoice.number} is now {invoice.status}",
    )
