"""Activation code tests: plan cards, course cards, limits and admin tools."""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mktemp(suffix='.db')}"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-that-is-long-enough-for-tests-123456"

from fastapi.testclient import TestClient  # noqa: E402
import pytest  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.database import init_db, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.services.subscription_service import SubscriptionService  # noqa: E402

client = TestClient(app)
init_db()


@pytest.fixture(autouse=True)
def codes_environment(monkeypatch):
    monkeypatch.setattr(settings, "PLATFORM_COMMISSION_PERCENT", 20)
    monkeypatch.setattr(settings, "EARNINGS_HOLD_DAYS", 0)
    monkeypatch.setattr(settings, "COURSE_PAYMENTS_ENABLED", True)
    session = SessionLocal()
    try:
        SubscriptionService(session).seed_plans()
    finally:
        session.close()
    yield


def register_user(role: str = "student") -> dict:
    suffix = uuid.uuid4().hex[:10]
    response = client.post("/api/v1/auth/register", json={
        "username": f"code_{suffix}",
        "email": f"code_{suffix}@example.com",
        "password": "secret123",
        "role": role,
    })
    assert response.status_code == 200, response.text
    data = response.json()
    return {"id": data["user_id"], "headers": {"Authorization": f"Bearer {data['access_token']}"}}


def create_admin() -> dict:
    from app.core.security import hash_password
    from app.models.user import User

    suffix = uuid.uuid4().hex[:8]
    session = SessionLocal()
    try:
        admin = User(
            username=f"code_admin_{suffix}",
            email=f"code_admin_{suffix}@example.com",
            password_hash=hash_password("secret123"),
            full_name="مدير الكروت",
            role="admin",
        )
        session.add(admin)
        session.commit()
        session.refresh(admin)
        admin_id = admin.id
    finally:
        session.close()
    token = client.post("/api/v1/auth/login", data={
        "username": f"code_admin_{suffix}",
        "password": "secret123",
    }).json()["access_token"]
    return {"id": admin_id, "headers": {"Authorization": f"Bearer {token}"}}


def create_course(headers: dict, price: int = 10000) -> int:
    response = client.post("/api/v1/courses", json={
        "title": f"دورة كرت {uuid.uuid4().hex[:6]}",
        "price": price,
        "is_published": True,
    }, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["id"]


def generate_batch(admin: dict, **payload) -> dict:
    response = client.post("/api/v1/billing/admin/codes/batch", json=payload, headers=admin["headers"])
    assert response.status_code == 200, response.text
    return response.json()


def redeem(code: str, headers: dict):
    return client.post("/api/v1/billing/redeem", json={"code": code}, headers=headers)


# ---------------------------------------------------------------------- plan
def test_plan_code_activates_a_subscription():
    admin = create_admin()
    student = register_user("student")
    plan = client.get("/api/v1/billing/plans").json()
    plan_id = next(item["id"] for item in plan if item["code"] == "student_pro")

    batch = generate_batch(admin, kind="plan", plan_id=plan_id, count=2, face_value=5000)
    assert len(batch["codes"]) == 2
    assert len(set(batch["codes"])) == 2
    assert batch["created"][0]["code_last4"]

    code = batch["codes"][0]
    redeemed = redeem(code, student["headers"])
    assert redeemed.status_code == 200, redeemed.text
    assert redeemed.json()["kind"] == "plan"
    assert redeemed.json()["subscription_id"] is not None

    current = client.get("/api/v1/billing/subscription", headers=student["headers"]).json()
    assert current["plan"]["code"] == "student_pro"
    assert current["subscription"]["status"] == "active"

    # The same card cannot be used twice by the same account.
    again = redeem(code, student["headers"])
    assert again.status_code == 400


def test_plan_code_with_duration_override():
    admin = create_admin()
    student = register_user("student")
    plan_id = next(
        item["id"] for item in client.get("/api/v1/billing/plans").json()
        if item["code"] == "student_pro"
    )
    batch = generate_batch(admin, kind="plan", plan_id=plan_id, count=1, duration_days=90)
    assert redeem(batch["codes"][0], student["headers"]).status_code == 200
    current = client.get("/api/v1/billing/subscription", headers=student["headers"]).json()
    assert current["days_remaining"] >= 89


# -------------------------------------------------------------------- course
def test_course_code_unlocks_course_and_pays_teacher():
    admin = create_admin()
    teacher = register_user("teacher")
    student = register_user("student")
    course_id = create_course(teacher["headers"], price=10000)

    batch = generate_batch(admin, kind="course", course_id=course_id, count=1, face_value=10000)
    redeemed = redeem(batch["codes"][0], student["headers"])
    assert redeemed.status_code == 200, redeemed.text
    assert redeemed.json()["kind"] == "course"
    assert redeemed.json()["enrollment_id"] is not None

    purchase = client.get(f"/api/v1/courses/{course_id}/purchase", headers=student["headers"])
    assert purchase.status_code == 200
    assert purchase.json()["purchase"]["status"] == "paid"

    assert client.post(
        f"/api/v1/courses/{course_id}/enroll", headers=student["headers"]
    ).status_code == 200

    summary = client.get("/api/v1/teacher/earnings/summary", headers=teacher["headers"]).json()
    assert summary["net_total"] == 8000
    assert summary["balance"] == 8000


# ------------------------------------------------------------------- guards
def test_invalid_disabled_expired_and_exhausted_codes():
    admin = create_admin()
    student = register_user("student")
    other = register_user("student")
    plan_id = next(
        item["id"] for item in client.get("/api/v1/billing/plans").json()
        if item["code"] == "student_pro"
    )

    invalid = redeem("AAAA-BBBB-CCCC-DDDD", student["headers"])
    assert invalid.status_code == 400

    # One-use card: the second account is rejected.
    single = generate_batch(admin, kind="plan", plan_id=plan_id, count=1, max_uses=1)
    assert redeem(single["codes"][0], student["headers"]).status_code == 200
    assert redeem(single["codes"][0], other["headers"]).status_code == 400

    # Disabled card.
    batch = generate_batch(admin, kind="plan", plan_id=plan_id, count=1)
    code_id = batch["created"][0]["id"]
    disabled = client.post(f"/api/v1/billing/admin/codes/{code_id}/disable", headers=admin["headers"])
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"
    assert redeem(batch["codes"][0], other["headers"]).status_code == 400

    # Expired card.
    expired = generate_batch(
        admin, kind="plan", plan_id=plan_id, count=1, expires_at="2020-01-01T00:00:00Z"
    )
    assert redeem(expired["codes"][0], other["headers"]).status_code == 400


def test_redeem_requires_authentication():
    response = client.post("/api/v1/billing/redeem", json={"code": "AAAA-BBBB-CCCC-DDDD"})
    assert response.status_code == 401


def test_code_admin_endpoints_are_admin_only():
    teacher = register_user("teacher")
    assert client.get("/api/v1/billing/admin/codes", headers=teacher["headers"]).status_code == 403
    assert client.post(
        "/api/v1/billing/admin/codes/batch",
        json={"kind": "plan", "plan_id": 1},
        headers=teacher["headers"],
    ).status_code == 403

    admin = create_admin()
    listed = client.get("/api/v1/billing/admin/codes", headers=admin["headers"])
    assert listed.status_code == 200
    # Only masked metadata leaves the server, never the plaintext code.
    assert all("code_hash" not in item for item in listed.json())
