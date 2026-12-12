"""Course marketplace tests: paid enrollments, earnings split and payouts.

Runs against a temporary SQLite database like the other suites.
"""
import json
import os
import sys
import tempfile
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mktemp(suffix='.db')}"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-that-is-long-enough-for-tests-123456"
WEBHOOK_SECRET = "test-marketplace-webhook-secret-123456"
os.environ["BILLING_WEBHOOK_SECRET"] = WEBHOOK_SECRET
os.environ["PAYMENT_PROVIDER"] = "hmac_json"

from fastapi.testclient import TestClient  # noqa: E402
import pytest  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.database import init_db, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.services.payment_gateway import compute_signature  # noqa: E402
from app.services.subscription_service import SubscriptionService  # noqa: E402

client = TestClient(app)
init_db()


@pytest.fixture(autouse=True)
def marketplace_environment(monkeypatch):
    """Marketplace settings are patched on the shared Settings singleton."""
    monkeypatch.setattr(settings, "BILLING_WEBHOOK_SECRET", WEBHOOK_SECRET)
    monkeypatch.setattr(settings, "PAYMENT_PROVIDER", "hmac_json")
    monkeypatch.setattr(settings, "COURSE_PAYMENTS_ENABLED", True)
    monkeypatch.setattr(settings, "PLATFORM_COMMISSION_PERCENT", 20)
    monkeypatch.setattr(settings, "EARNINGS_HOLD_DAYS", 0)
    monkeypatch.setattr(settings, "MIN_PAYOUT_AMOUNT", 1000)
    session = SessionLocal()
    try:
        SubscriptionService(session).seed_plans()
    finally:
        session.close()
    yield


def register_user(role: str = "student") -> dict:
    suffix = uuid.uuid4().hex[:10]
    response = client.post("/api/v1/auth/register", json={
        "username": f"mkt_{suffix}",
        "email": f"mkt_{suffix}@example.com",
        "password": "secret123",
        "role": role,
    })
    assert response.status_code == 200, response.text
    data = response.json()
    return {
        "id": data["user_id"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


def create_admin() -> dict:
    from app.core.security import hash_password
    from app.models.user import User

    suffix = uuid.uuid4().hex[:8]
    session = SessionLocal()
    try:
        admin = User(
            username=f"mkt_admin_{suffix}",
            email=f"mkt_admin_{suffix}@example.com",
            password_hash=hash_password("secret123"),
            full_name="مدير السوق",
            role="admin",
        )
        session.add(admin)
        session.commit()
        session.refresh(admin)
        admin_id = admin.id
    finally:
        session.close()

    token = client.post("/api/v1/auth/login", data={
        "username": f"mkt_admin_{suffix}",
        "password": "secret123",
    }).json()["access_token"]
    return {"id": admin_id, "headers": {"Authorization": f"Bearer {token}"}}


def create_course(headers: dict, price: int = 10000, published: bool = True) -> int:
    response = client.post("/api/v1/courses", json={
        "title": f"دورة {uuid.uuid4().hex[:6]}",
        "description": "دورة اختبار السوق",
        "price": price,
        "is_published": published,
    }, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["id"]


def purchase(course_id: int, headers: dict) -> dict:
    response = client.post(f"/api/v1/courses/{course_id}/purchase", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def confirm(invoice_id: int, admin: dict):
    return client.post(
        f"/api/v1/billing/admin/invoices/{invoice_id}/confirm",
        json={"provider_ref": f"TRANSFER-{uuid.uuid4().hex[:6]}"},
        headers=admin["headers"],
    )


def enroll(course_id: int, headers: dict):
    return client.post(f"/api/v1/courses/{course_id}/enroll", headers=headers)


# ------------------------------------------------------------------ purchases
def test_free_course_enrolls_without_payment():
    teacher = register_user("teacher")
    student = register_user("student")
    course_id = create_course(teacher["headers"], price=0)

    response = enroll(course_id, student["headers"])
    assert response.status_code == 200, response.text


def test_owner_enters_own_paid_course_without_paying():
    teacher = register_user("teacher")
    course_id = create_course(teacher["headers"], price=25000)

    response = enroll(course_id, teacher["headers"])
    assert response.status_code == 200, response.text


def test_paid_course_requires_payment_then_unlocks_once():
    teacher = register_user("teacher")
    student = register_user("student")
    admin = create_admin()
    course_id = create_course(teacher["headers"], price=10000)

    blocked = enroll(course_id, student["headers"])
    assert blocked.status_code == 402, blocked.text

    checkout = purchase(course_id, student["headers"])
    assert checkout["purchase"]["status"] == "pending"
    assert checkout["invoice"]["status"] == "pending"
    assert checkout["invoice"]["amount"] == 10000
    assert checkout["instructions"]

    # Still locked while the invoice is unpaid.
    assert enroll(course_id, student["headers"]).status_code == 402

    confirmed = confirm(checkout["invoice"]["id"], admin)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "paid"

    # Idempotent: a repeated confirmation changes nothing.
    again = confirm(checkout["invoice"]["id"], admin)
    assert again.status_code == 200, again.text

    status = client.get(f"/api/v1/courses/{course_id}/purchase", headers=student["headers"])
    assert status.status_code == 200
    assert status.json()["purchase"]["status"] == "paid"

    unlocked = enroll(course_id, student["headers"])
    assert unlocked.status_code == 200, unlocked.text

    # Exactly one enrollment and one ledger line.
    analytics = client.get(
        f"/api/v1/courses/{course_id}/analytics", headers=teacher["headers"]
    ).json()
    assert analytics["total_enrollments"] == 1

    summary = client.get("/api/v1/teacher/earnings/summary", headers=teacher["headers"]).json()
    assert summary["gross_total"] == 10000
    assert summary["platform_fee_total"] == 2000
    assert summary["net_total"] == 8000
    assert summary["balance"] == 8000

    earnings = client.get("/api/v1/teacher/earnings", headers=teacher["headers"]).json()
    assert len(earnings) == 1
    assert earnings[0]["net_amount"] == 8000
    assert earnings[0]["commission_percent"] == 20

    # Buying again is rejected; the student already owns the course.
    duplicate = client.post(f"/api/v1/courses/{course_id}/purchase", headers=student["headers"])
    assert duplicate.status_code == 409


def test_purchase_rejects_free_course_and_own_course():
    teacher = register_user("teacher")
    student = register_user("student")
    free_id = create_course(teacher["headers"], price=0)

    assert client.post(
        f"/api/v1/courses/{free_id}/purchase", headers=student["headers"]
    ).status_code == 400

    paid_id = create_course(teacher["headers"], price=5000)
    assert client.post(
        f"/api/v1/courses/{paid_id}/purchase", headers=teacher["headers"]
    ).status_code == 400


def test_purchase_can_be_resumed_while_invoice_pending():
    teacher = register_user("teacher")
    student = register_user("student")
    course_id = create_course(teacher["headers"], price=7000)

    first = purchase(course_id, student["headers"])
    second = purchase(course_id, student["headers"])
    assert second["invoice"]["number"] == first["invoice"]["number"]
    assert second["purchase"]["id"] == first["purchase"]["id"]


def test_webhook_payment_fulfills_the_purchase():
    teacher = register_user("teacher")
    student = register_user("student")
    course_id = create_course(teacher["headers"], price=12000)
    checkout = purchase(course_id, student["headers"])
    invoice_number = checkout["invoice"]["number"]

    body = json.dumps({
        "event": "invoice.paid",
        "invoice_number": invoice_number,
        "external_id": "GW-123",
    }).encode("utf-8")
    timestamp = str(int(time.time()))
    signature = compute_signature(body, WEBHOOK_SECRET, timestamp)
    response = client.post(
        "/api/v1/billing/webhook",
        content=body,
        headers={"X-Timestamp": timestamp, "X-Signature": signature},
    )
    assert response.status_code == 200, response.text

    status = client.get(f"/api/v1/courses/{course_id}/purchase", headers=student["headers"])
    assert status.json()["purchase"]["status"] == "paid"
    assert enroll(course_id, student["headers"]).status_code == 200

    summary = client.get("/api/v1/teacher/earnings/summary", headers=teacher["headers"]).json()
    assert summary["net_total"] == 9600  # 12000 - 20%


# -------------------------------------------------------------------- payouts
def test_payout_lifecycle_and_balance_guard():
    teacher = register_user("teacher")
    student = register_user("student")
    admin = create_admin()
    course_id = create_course(teacher["headers"], price=10000)
    checkout = purchase(course_id, student["headers"])
    assert confirm(checkout["invoice"]["id"], admin).status_code == 200

    # Below the configured minimum.
    below = client.post("/api/v1/teacher/payouts", json={"amount": 500}, headers=teacher["headers"])
    assert below.status_code == 400

    over = client.post("/api/v1/teacher/payouts", json={"amount": 9000}, headers=teacher["headers"])
    assert over.status_code == 400

    requested = client.post("/api/v1/teacher/payouts", json={"amount": 8000}, headers=teacher["headers"])
    assert requested.status_code == 200, requested.text
    payout_id = requested.json()["id"]
    assert requested.json()["status"] == "requested"

    # Requested money is reserved: a second request is refused.
    second = client.post("/api/v1/teacher/payouts", json={"amount": 1000}, headers=teacher["headers"])
    assert second.status_code == 400

    approved = client.post(
        f"/api/v1/billing/admin/payouts/{payout_id}/approve",
        json={},
        headers=admin["headers"],
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"

    # Settling requires a transfer reference.
    missing_ref = client.post(
        f"/api/v1/billing/admin/payouts/{payout_id}/mark-paid",
        json={},
        headers=admin["headers"],
    )
    assert missing_ref.status_code == 400

    paid = client.post(
        f"/api/v1/billing/admin/payouts/{payout_id}/mark-paid",
        json={"reference": "ZAIN-777"},
        headers=admin["headers"],
    )
    assert paid.status_code == 200, paid.text
    assert paid.json()["status"] == "paid"

    summary = client.get("/api/v1/teacher/earnings/summary", headers=teacher["headers"]).json()
    assert summary["paid_out_total"] == 8000
    assert summary["balance"] == 0

    history = client.get("/api/v1/teacher/payouts", headers=teacher["headers"]).json()
    assert len(history) == 1
    assert history[0]["reference"] == "ZAIN-777"


def test_rejected_payout_releases_the_balance():
    teacher = register_user("teacher")
    student = register_user("student")
    admin = create_admin()
    course_id = create_course(teacher["headers"], price=10000)
    checkout = purchase(course_id, student["headers"])
    confirm(checkout["invoice"]["id"], admin)

    requested = client.post("/api/v1/teacher/payouts", json={"amount": 8000}, headers=teacher["headers"])
    payout_id = requested.json()["id"]
    rejected = client.post(
        f"/api/v1/billing/admin/payouts/{payout_id}/reject",
        json={"note": "بيانات الحساب غير مكتملة"},
        headers=admin["headers"],
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"

    summary = client.get("/api/v1/teacher/earnings/summary", headers=teacher["headers"]).json()
    assert summary["balance"] == 8000


def test_payout_endpoints_are_admin_only():
    teacher = register_user("teacher")
    assert client.get("/api/v1/billing/admin/payouts", headers=teacher["headers"]).status_code == 403
    assert client.post(
        "/api/v1/billing/admin/payouts/1/approve", json={}, headers=teacher["headers"]
    ).status_code == 403


# ------------------------------------------------------------------- refunds
def test_refund_reverses_earning_and_revokes_access():
    teacher = register_user("teacher")
    student = register_user("student")
    admin = create_admin()
    course_id = create_course(teacher["headers"], price=10000)
    checkout = purchase(course_id, student["headers"])
    confirm(checkout["invoice"]["id"], admin)
    assert enroll(course_id, student["headers"]).status_code == 200

    refunded = client.post(
        f"/api/v1/billing/admin/invoices/{checkout['invoice']['id']}/refund",
        headers=admin["headers"],
    )
    assert refunded.status_code == 200, refunded.text
    assert refunded.json()["status"] == "refunded"

    assert enroll(course_id, student["headers"]).status_code == 402

    summary = client.get("/api/v1/teacher/earnings/summary", headers=teacher["headers"]).json()
    assert summary["available_total"] == 0
    assert summary["balance"] == 0
    assert summary["gross_total"] == 0

    # A subscription invoice cannot be refunded through the course endpoint.
    other = register_user("student")
    subscribe = client.post(
        "/api/v1/billing/subscribe", json={"plan_code": "student_pro"}, headers=other["headers"]
    )
    not_course = client.post(
        f"/api/v1/billing/admin/invoices/{subscribe.json()['invoice']['id']}/refund",
        headers=admin["headers"],
    )
    assert not_course.status_code == 400
