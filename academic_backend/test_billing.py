"""Subscription, plan limit and billing webhook tests.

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
os.environ["BILLING_WEBHOOK_SECRET"] = "test-webhook-secret-value-1234567890"
os.environ["PAYMENT_PROVIDER"] = "hmac_json"

from fastapi.testclient import TestClient  # noqa: E402
import pytest  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.database import init_db, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.services.payment_gateway import (  # noqa: E402
    WebhookSignatureError,
    compute_signature,
    verify_webhook_signature,
)
from app.services.subscription_service import (  # noqa: E402
    FREE_PLAN_CODE,
    FREE_TEACHER_PLAN_CODE,
    SubscriptionService,
    current_period,
)

client = TestClient(app)
init_db()

WEBHOOK_SECRET = "test-webhook-secret-value-1234567890"


@pytest.fixture(autouse=True)
def billing_environment(monkeypatch):
    """Billing settings are set on the shared Settings singleton.

    Another test module may have imported the app first, so the values are
    patched here instead of relying on module import order.
    """
    monkeypatch.setattr(settings, "BILLING_WEBHOOK_SECRET", WEBHOOK_SECRET)
    monkeypatch.setattr(settings, "PAYMENT_PROVIDER", "hmac_json")
    session = SessionLocal()
    try:
        SubscriptionService(session).seed_plans()
    finally:
        session.close()
    yield


def register_user(role: str = "student") -> dict:
    suffix = uuid.uuid4().hex[:10]
    response = client.post("/api/v1/auth/register", json={
        "username": f"bill_{suffix}",
        "email": f"bill_{suffix}@example.com",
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

    session = SessionLocal()
    try:
        suffix = uuid.uuid4().hex[:8]
        admin = User(
            username=f"admin_{suffix}",
            email=f"admin_{suffix}@example.com",
            password_hash=hash_password("secret123"),
            full_name="مدير الفوترة",
            role="admin",
        )
        session.add(admin)
        session.commit()
        session.refresh(admin)
        admin_id = admin.id
    finally:
        session.close()

    token = client.post("/api/v1/auth/login", data={
        "username": f"admin_{suffix}",
        "password": "secret123",
    }).json()["access_token"]
    return {"id": admin_id, "headers": {"Authorization": f"Bearer {token}"}}


def test_default_plans_are_seeded_once():
    session = SessionLocal()
    try:
        service = SubscriptionService(session)
        before = len(service.list_plans())
        created = service.seed_plans()
        plans = {plan.code: plan for plan in service.list_plans()}
        again = service.seed_plans()
    finally:
        session.close()

    # Seeding is idempotent: it only inserts the plans that are missing.
    assert created == len(plans) - before
    assert again == 0
    assert len(plans) == 6
    assert FREE_PLAN_CODE in plans
    assert FREE_TEACHER_PLAN_CODE in plans
    assert plans["school"].max_courses == -1
    assert plans[FREE_TEACHER_PLAN_CODE].max_courses == 2


def test_new_user_gets_free_plan_and_usage_endpoint():
    user = register_user("student")
    response = client.get("/api/v1/billing/subscription", headers=user["headers"])
    assert response.status_code == 200, response.text
    payload = response.json()

    assert payload["plan"]["code"] == FREE_PLAN_CODE
    assert payload["subscription"] is None
    assert payload["usage"]["period"] == current_period()

    keys = {metric["key"] for metric in payload["usage"]["metrics"]}
    assert {"courses", "enrolled_courses", "storage", "ai_generations"} <= keys

    usage = client.get("/api/v1/billing/usage", headers=user["headers"])
    assert usage.status_code == 200
    assert usage.json()["ai_generations"] == 0


def test_free_teacher_plan_blocks_extra_courses_with_402():
    teacher = register_user("teacher")

    for index in range(2):
        created = client.post("/api/v1/courses", json={
            "title": f"دورة {index}",
            "description": "وصف",
            "price": 0,
        }, headers=teacher["headers"])
        assert created.status_code == 200, created.text

    blocked = client.post("/api/v1/courses", json={
        "title": "دورة ثالثة",
        "price": 0,
    }, headers=teacher["headers"])
    assert blocked.status_code == 402, blocked.text
    assert "الحد الأقصى" in blocked.json()["detail"]

    # Upgrading lifts the limit.
    subscribe = client.post("/api/v1/billing/subscribe", json={
        "plan_code": "teacher_pro",
    }, headers=teacher["headers"])
    assert subscribe.status_code == 200, subscribe.text
    invoice = subscribe.json()["invoice"]

    admin = create_admin()
    confirmed = client.post(
        f"/api/v1/billing/admin/invoices/{invoice['id']}/confirm",
        json={"provider_ref": "TRANSFER-1"},
        headers=admin["headers"],
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "paid"

    after = client.post("/api/v1/courses", json={
        "title": "دورة رابعة",
        "price": 0,
    }, headers=teacher["headers"])
    assert after.status_code == 200, after.text


def test_subscription_lifecycle_pending_to_active_to_cancel():
    user = register_user("student")
    admin = create_admin()

    subscribe = client.post("/api/v1/billing/subscribe", json={
        "plan_code": "student_pro",
        "seats": 3,
    }, headers=user["headers"])
    assert subscribe.status_code == 200, subscribe.text
    body = subscribe.json()
    invoice_number = body["invoice"]["number"]
    assert body["invoice"]["status"] == "pending"
    assert body["invoice"]["amount"] == 5000
    assert body["subscription"]["status"] == "pending"
    assert body["instructions"]

    # Not active before payment.
    assert client.get(
        "/api/v1/billing/subscription", headers=user["headers"]
    ).json()["plan"]["code"] == FREE_PLAN_CODE

    invoices = client.get("/api/v1/billing/invoices", headers=user["headers"])
    assert invoices.status_code == 200
    assert [item["number"] for item in invoices.json()] == [invoice_number]

    pending = client.post(
        f"/api/v1/billing/admin/invoices/{body['invoice']['id']}/confirm",
        json={},
        headers=admin["headers"],
    )
    assert pending.status_code == 200, pending.text
    assert pending.json()["period_end"] is not None

    current = client.get("/api/v1/billing/subscription", headers=user["headers"])
    assert current.json()["plan"]["code"] == "student_pro"
    assert current.json()["subscription"]["status"] == "active"
    assert current.json()["subscription"]["seats"] == 3
    assert current.json()["days_remaining"] is not None

    cancelled = client.post("/api/v1/billing/subscription/cancel", headers=user["headers"])
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["subscription"]["auto_renew"] is False


def test_students_hit_enrollment_limit_on_free_plan():
    teacher = register_user("teacher")
    course_ids = []
    for index in range(2):
        created = client.post("/api/v1/courses", json={
            "title": f"دورة التسجيل {index}",
            "price": 0,
            "is_published": True,
        }, headers=teacher["headers"])
        assert created.status_code == 200, created.text
        course_ids.append(created.json()["id"])

    student = register_user("student")
    first = client.post(f"/api/v1/courses/{course_ids[0]}/enroll", headers=student["headers"])
    assert first.status_code == 200, first.text

    second = client.post(f"/api/v1/courses/{course_ids[1]}/enroll", headers=student["headers"])
    assert second.status_code == 402, second.text

    # Re-enrolling in the same course stays allowed.
    again = client.post(f"/api/v1/courses/{course_ids[0]}/enroll", headers=student["headers"])
    assert again.status_code == 200, again.text


def test_ai_generation_limit_is_enforced_and_counted(tmp_path):
    teacher = register_user("teacher")
    admin = create_admin()

    # Upgrade so the limit is generous, then verify the counter moves.
    subscribe = client.post("/api/v1/billing/subscribe", json={"plan_code": "teacher_pro"}, headers=teacher["headers"])
    assert subscribe.status_code == 200, subscribe.text
    client.post(
        f"/api/v1/billing/admin/invoices/{subscribe.json()['invoice']['id']}/confirm",
        json={},
        headers=admin["headers"],
    )

    source = tmp_path / "ai_limit.txt"
    source.write_text("محتوى ملزمة للاختبار", encoding="utf-8")
    with source.open("rb") as handle:
        upload = client.post(
            "/api/v1/exam-papers/upload",
            files={"file": ("ai_limit.txt", handle, "text/plain")},
            data={"title": "ملزمة الحد"},
            headers=teacher["headers"],
        )
    assert upload.status_code == 200, upload.text
    paper_id = upload.json()["paper"]["id"]

    processed = client.post(
        f"/api/v1/exam-papers/{paper_id}/process",
        json={"paper_id": paper_id, "content_types": ["summary"]},
        headers=teacher["headers"],
    )
    assert processed.status_code == 200, processed.text

    usage = client.get("/api/v1/billing/usage", headers=teacher["headers"])
    assert usage.json()["ai_generations"] == 1


def test_webhook_requires_a_valid_signature():
    user = register_user("student")
    subscribe = client.post("/api/v1/billing/subscribe", json={"plan_code": "student_pro"}, headers=user["headers"])
    invoice_number = subscribe.json()["invoice"]["number"]

    body = json.dumps({"event": "invoice.paid", "invoice_number": invoice_number}).encode("utf-8")

    unsigned = client.post("/api/v1/billing/webhook", content=body,
                           headers={"Content-Type": "application/json"})
    assert unsigned.status_code == 400
    assert unsigned.json()["detail"] == "Missing X-Signature or X-Timestamp headers"

    timestamp = str(int(time.time()))
    bad_signature = client.post(
        "/api/v1/billing/webhook",
        content=body,
        headers={"X-Timestamp": timestamp, "X-Signature": "deadbeef"},
    )
    assert bad_signature.status_code == 400
    assert "Invalid webhook signature" in bad_signature.json()["detail"]

    stale = str(int(time.time()) - 10_000)
    stale_signature = compute_signature(body, WEBHOOK_SECRET, stale)
    replayed = client.post(
        "/api/v1/billing/webhook",
        content=body,
        headers={"X-Timestamp": stale, "X-Signature": stale_signature},
    )
    assert replayed.status_code == 400
    assert "outside the allowed window" in replayed.json()["detail"]

    signature = compute_signature(body, WEBHOOK_SECRET, timestamp)
    accepted = client.post(
        "/api/v1/billing/webhook",
        content=body,
        headers={"X-Timestamp": timestamp, "X-Signature": signature},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["accepted"] is True
    assert accepted.json()["invoice_number"] == invoice_number

    current = client.get("/api/v1/billing/subscription", headers=user["headers"])
    assert current.json()["plan"]["code"] == "student_pro"

    invoices = client.get("/api/v1/billing/invoices", headers=user["headers"])
    assert invoices.json()[0]["status"] == "paid"


def test_webhook_for_unknown_invoice_is_rejected():
    body = json.dumps({"event": "invoice.paid", "invoice_number": "INV-does-not-exist"}).encode("utf-8")
    timestamp = str(int(time.time()))
    signature = compute_signature(body, WEBHOOK_SECRET, timestamp)
    response = client.post(
        "/api/v1/billing/webhook",
        content=body,
        headers={"X-Timestamp": timestamp, "X-Signature": signature},
    )
    assert response.status_code == 404


def test_signature_helper_guards_missing_secret():
    body = b"{}"
    timestamp = "1700000000"
    signature = compute_signature(body, "some-secret", timestamp)
    try:
        verify_webhook_signature(body, {"X-Signature": signature, "X-Timestamp": timestamp}, secret="")
    except WebhookSignatureError as error:
        assert "BILLING_WEBHOOK_SECRET" in str(error)
    else:
        raise AssertionError("expected WebhookSignatureError")


def test_admin_endpoints_are_restricted_to_admins():
    teacher = register_user("teacher")
    assert client.get("/api/v1/billing/admin/summary", headers=teacher["headers"]).status_code == 403
    assert client.get("/api/v1/billing/admin/subscriptions", headers=teacher["headers"]).status_code == 403
    assert client.get("/api/v1/billing/admin/invoices", headers=teacher["headers"]).status_code == 403
    assert client.post(
        "/api/v1/billing/admin/invoices/1/confirm", json={}, headers=teacher["headers"]
    ).status_code == 403

    admin = create_admin()
    summary = client.get("/api/v1/billing/admin/summary", headers=admin["headers"])
    assert summary.status_code == 200
    body = summary.json()
    assert body["currency"]
    assert body["revenue_total"] >= 0
    assert isinstance(body["subscriptions_by_plan"], dict)


def test_admin_can_extend_a_subscription():
    user = register_user("student")
    admin = create_admin()
    subscribe = client.post("/api/v1/billing/subscribe", json={"plan_code": "student_pro"}, headers=user["headers"])
    subscription_id = subscribe.json()["subscription"]["id"]
    client.post(
        f"/api/v1/billing/admin/invoices/{subscribe.json()['invoice']['id']}/confirm",
        json={},
        headers=admin["headers"],
    )

    before = client.get("/api/v1/billing/subscription", headers=user["headers"]).json()["days_remaining"]
    extended = client.post(
        f"/api/v1/billing/admin/subscriptions/{subscription_id}/extend",
        json={"days": 30, "notes": "تعويض دعم"},
        headers=admin["headers"],
    )
    assert extended.status_code == 200, extended.text
    assert extended.json()["status"] == "active"
    after = client.get("/api/v1/billing/subscription", headers=user["headers"]).json()["days_remaining"]
    assert after > before


def test_unknown_plan_is_rejected():
    user = register_user("student")
    response = client.post("/api/v1/billing/subscribe", json={"plan_code": "gold"}, headers=user["headers"])
    assert response.status_code == 404
