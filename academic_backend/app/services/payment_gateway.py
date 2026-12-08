"""Payment gateway abstraction and signed webhook verification.

The platform ships with a `manual` gateway (invoices confirmed by an admin),
which fits local payment rails. A real gateway (ZainCash, FastPay, Stripe...) only
has to implement the same three methods and be registered in `GATEWAYS`.
"""
import hashlib
import hmac
import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


class WebhookSignatureError(Exception):
    """Raised when a gateway callback cannot be trusted."""


@dataclass
class CheckoutSession:
    url: Optional[str]
    instructions: str
    provider: str
    reference: Optional[str] = None


@dataclass
class GatewayEvent:
    """A verified gateway callback."""

    event_type: str
    invoice_number: Optional[str] = None
    external_id: Optional[str] = None
    amount: Optional[int] = None
    currency: str = "IQD"
    payload: Dict[str, Any] = field(default_factory=dict)


class PaymentGateway(ABC):
    name: str = "base"

    @abstractmethod
    def create_checkout(self, invoice, plan) -> CheckoutSession:
        """Return where/how the user should pay for a given invoice."""

    @abstractmethod
    def parse_event(self, body: bytes, headers: Dict[str, str]) -> GatewayEvent:
        """Verify the callback signature and convert it into a GatewayEvent."""


class ManualGateway(PaymentGateway):
    """No online gateway: the admin confirms the transfer out of band."""

    name = "manual"

    def create_checkout(self, invoice, plan) -> CheckoutSession:
        return CheckoutSession(
            url=None,
            instructions=settings.BILLING_PAYMENT_INSTRUCTIONS,
            provider=self.name,
            reference=invoice.number,
        )

    def parse_event(self, body: bytes, headers: Dict[str, str]) -> GatewayEvent:
        # The manual gateway has no callbacks; admin confirmation uses the API.
        raise WebhookSignatureError("The manual gateway does not send callbacks")


def compute_signature(body: bytes, secret: str, timestamp: str) -> str:
    """HMAC-SHA256 over `timestamp.body`, hex encoded."""
    message = timestamp.encode("utf-8") + b"." + body
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_webhook_signature(
    body: bytes,
    headers: Dict[str, str],
    secret: Optional[str] = None,
    tolerance: Optional[int] = None,
) -> None:
    """Validate `X-Signature` / `X-Timestamp` headers or raise.

    A shared secret is mandatory: without one any caller could mark invoices as
    paid. Comparison is constant-time and the timestamp guards against replay.
    """
    secret = (secret if secret is not None else settings.BILLING_WEBHOOK_SECRET).strip()
    if not secret:
        raise WebhookSignatureError(
            "BILLING_WEBHOOK_SECRET is not configured; gateway callbacks are disabled"
        )

    normalized = {key.lower(): value for key, value in headers.items()}
    signature = (normalized.get("x-signature") or "").strip()
    timestamp = (normalized.get("x-timestamp") or "").strip()
    if not signature or not timestamp:
        raise WebhookSignatureError("Missing X-Signature or X-Timestamp headers")

    try:
        sent_at = float(timestamp)
    except ValueError as exc:
        raise WebhookSignatureError("Invalid X-Timestamp header") from exc

    allowed = tolerance if tolerance is not None else settings.BILLING_WEBHOOK_TOLERANCE_SECONDS
    if abs(time.time() - sent_at) > allowed:
        raise WebhookSignatureError("Webhook timestamp is outside the allowed window")

    expected = compute_signature(body, secret, timestamp)
    if not hmac.compare_digest(expected, signature):
        raise WebhookSignatureError("Invalid webhook signature")


class HmacJsonGateway(PaymentGateway):
    """Reference adapter for gateways that POST signed JSON.

    Expected payload: `{"event": "invoice.paid", "invoice_number": "INV-...",
    "external_id": "...", "amount": 25000, "currency": "IQD"}`.
    """

    name = "hmac_json"

    def create_checkout(self, invoice, plan) -> CheckoutSession:
        return CheckoutSession(
            url=None,
            instructions=settings.BILLING_PAYMENT_INSTRUCTIONS,
            provider=self.name,
            reference=invoice.number,
        )

    def parse_event(self, body: bytes, headers: Dict[str, str]) -> GatewayEvent:
        verify_webhook_signature(body, headers)
        try:
            data = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise WebhookSignatureError("Webhook body is not valid JSON") from exc
        if not isinstance(data, dict):
            raise WebhookSignatureError("Webhook body must be a JSON object")

        event_type = str(data.get("event") or "").strip()
        if not event_type:
            raise WebhookSignatureError("Webhook body is missing the 'event' field")

        return GatewayEvent(
            event_type=event_type,
            invoice_number=data.get("invoice_number"),
            external_id=data.get("external_id"),
            amount=data.get("amount"),
            currency=str(data.get("currency") or settings.BILLING_CURRENCY),
            payload=data,
        )


GATEWAYS: Dict[str, PaymentGateway] = {
    "manual": ManualGateway(),
    "hmac_json": HmacJsonGateway(),
}


def get_gateway(name: Optional[str] = None) -> PaymentGateway:
    key = (name or settings.PAYMENT_PROVIDER or "manual").strip().lower()
    gateway = GATEWAYS.get(key)
    if gateway is None:
        logger.warning("Unknown payment provider %r; falling back to manual", key)
        return GATEWAYS["manual"]
    return gateway
