"""Course and instructor review tests: verification, aggregates, moderation."""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mktemp(suffix='.db')}"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-that-is-long-enough-for-tests-123456"

from fastapi.testclient import TestClient  # noqa: E402
import pytest  # noqa: E402
from app.core.database import init_db, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.services.subscription_service import SubscriptionService  # noqa: E402

client = TestClient(app)
init_db()


@pytest.fixture(autouse=True)
def reviews_environment():
    session = SessionLocal()
    try:
        SubscriptionService(session).seed_plans()
    finally:
        session.close()
    yield


def register_user(role: str = "student") -> dict:
    suffix = uuid.uuid4().hex[:10]
    response = client.post("/api/v1/auth/register", json={
        "username": f"rev_{suffix}",
        "email": f"rev_{suffix}@example.com",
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
            username=f"rev_admin_{suffix}",
            email=f"rev_admin_{suffix}@example.com",
            password_hash=hash_password("secret123"),
            role="admin",
        )
        session.add(admin)
        session.commit()
    finally:
        session.close()
    token = client.post("/api/v1/auth/login", data={
        "username": f"rev_admin_{suffix}",
        "password": "secret123",
    }).json()["access_token"]
    return {"headers": {"Authorization": f"Bearer {token}"}}


def create_course(headers: dict) -> int:
    response = client.post("/api/v1/courses", json={
        "title": f"دورة تقييم {uuid.uuid4().hex[:6]}",
        "price": 0,
        "is_published": True,
    }, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["id"]


def enroll(course_id: int, headers: dict) -> None:
    response = client.post(f"/api/v1/courses/{course_id}/enroll", headers=headers)
    assert response.status_code == 200, response.text


def review_course(course_id: int, headers: dict, rating: int, comment: str = "شرح ممتاز"):
    return client.post(
        f"/api/v1/courses/{course_id}/reviews",
        json={"rating": rating, "comment": comment},
        headers=headers,
    )


def test_only_enrolled_students_can_review():
    teacher = register_user("teacher")
    student = register_user("student")
    course_id = create_course(teacher["headers"])

    blocked = review_course(course_id, student["headers"], 5)
    assert blocked.status_code == 403, blocked.text

    enroll(course_id, student["headers"])
    created = review_course(course_id, student["headers"], 5, "أفضل دورة")
    assert created.status_code == 200, created.text
    assert created.json()["rating"] == 5
    assert created.json()["username"]

    # The owner cannot review their own course.
    own = review_course(course_id, teacher["headers"], 5)
    assert own.status_code == 400


def test_review_is_upserted_and_aggregates_update():
    teacher = register_user("teacher")
    student = register_user("student")
    course_id = create_course(teacher["headers"])
    enroll(course_id, student["headers"])

    assert review_course(course_id, student["headers"], 4).status_code == 200
    course = client.get(f"/api/v1/courses/{course_id}").json()
    assert course["ratings_count"] == 1
    assert course["average_rating"] == 4.0

    # Second call edits the same review instead of creating another.
    assert review_course(course_id, student["headers"], 2, "تحديث").status_code == 200
    course = client.get(f"/api/v1/courses/{course_id}").json()
    assert course["ratings_count"] == 1
    assert course["average_rating"] == 2.0

    listing = client.get(f"/api/v1/courses/{course_id}/reviews").json()
    assert listing["ratings_count"] == 1
    assert len(listing["items"]) == 1
    assert listing["items"][0]["comment"] == "تحديث"


def test_rating_bounds_and_authentication():
    teacher = register_user("teacher")
    student = register_user("student")
    course_id = create_course(teacher["headers"])
    enroll(course_id, student["headers"])

    assert review_course(course_id, student["headers"], 0).status_code == 422
    assert review_course(course_id, student["headers"], 6).status_code == 422

    anonymous = client.post(f"/api/v1/courses/{course_id}/reviews", json={"rating": 5})
    assert anonymous.status_code == 401


def test_moderation_hides_and_restores_a_review():
    teacher = register_user("teacher")
    student = register_user("student")
    admin = create_admin()
    course_id = create_course(teacher["headers"])
    enroll(course_id, student["headers"])
    review_id = review_course(course_id, student["headers"], 5).json()["id"]

    assert client.get("/api/v1/admin/reviews", headers=teacher["headers"]).status_code == 403

    hidden = client.post(
        f"/api/v1/admin/reviews/course/{review_id}/hide",
        json={"reason": "محتوى غير مناسب"},
        headers=admin["headers"],
    )
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["status"] == "hidden"

    listing = client.get(f"/api/v1/courses/{course_id}/reviews").json()
    assert listing["items"] == []
    assert client.get(f"/api/v1/courses/{course_id}").json()["ratings_count"] == 0

    restored = client.post(
        f"/api/v1/admin/reviews/course/{review_id}/unhide",
        json={},
        headers=admin["headers"],
    )
    assert restored.status_code == 200, restored.text
    assert client.get(f"/api/v1/courses/{course_id}/reviews").json()["ratings_count"] == 1


def test_owner_can_delete_review_and_aggregate_drops():
    teacher = register_user("teacher")
    student = register_user("student")
    course_id = create_course(teacher["headers"])
    enroll(course_id, student["headers"])
    review_id = review_course(course_id, student["headers"], 3).json()["id"]

    deleted = client.delete(f"/api/v1/reviews/{review_id}", headers=student["headers"])
    assert deleted.status_code == 200, deleted.text
    assert client.get(f"/api/v1/courses/{course_id}").json()["ratings_count"] == 0


def test_instructor_review_requires_prior_study():
    teacher = register_user("teacher")
    student = register_user("student")
    course_id = create_course(teacher["headers"])

    blocked = client.post(
        f"/api/v1/teachers/{teacher['id']}/reviews",
        json={"rating": 5},
        headers=student["headers"],
    )
    assert blocked.status_code == 403, blocked.text

    enroll(course_id, student["headers"])
    created = client.post(
        f"/api/v1/teachers/{teacher['id']}/reviews",
        json={"rating": 4, "comment": "أستاذ متعاون"},
        headers=student["headers"],
    )
    assert created.status_code == 200, created.text

    profile = client.get(f"/api/v1/teachers/{teacher['id']}").json()
    assert profile["teacher_id"] == teacher["id"]
    assert profile["ratings_count"] == 1
    assert profile["average_rating"] == 4.0
    assert profile["published_courses"] == 1

    listing = client.get(f"/api/v1/teachers/{teacher['id']}/reviews").json()
    assert len(listing["items"]) == 1
    assert listing["items"][0]["teacher_id"] == teacher["id"]
