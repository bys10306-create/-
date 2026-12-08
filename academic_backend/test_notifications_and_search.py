"""In-app notification and unified search tests."""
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
from app.core.database import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.notification_service import (  # noqa: E402
    NotificationService,
    TYPE_SYSTEM,
)
from app.services.search_service import MIN_QUERY_LENGTH, SearchService  # noqa: E402

client = TestClient(app)
init_db()


def register_user(role: str = "student", **overrides) -> dict:
    suffix = uuid.uuid4().hex[:10]
    payload = {
        "username": f"notif_{suffix}",
        "email": f"notif_{suffix}@example.com",
        "password": "secret123",
        "role": role,
    }
    payload.update(overrides)
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 200, response.text
    data = response.json()
    return {
        "id": data["user_id"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


def get_user(user_id: int):
    from app.models.user import User

    session = SessionLocal()
    try:
        return session.query(User).filter(User.id == user_id).first()
    finally:
        session.close()


# --------------------------------------------------------------- notifications
def test_notification_requires_authentication():
    assert client.get("/api/v1/notifications").status_code == 401
    assert client.get("/api/v1/notifications/unread-count").status_code == 401


def test_create_and_list_notifications():
    user = register_user()
    session = SessionLocal()
    try:
        service = NotificationService(session)
        service.create(user["id"], TYPE_SYSTEM, "مرحباً", "نصيحة بداية", link="/courses")
        service.create(user["id"], TYPE_SYSTEM, "إشعار ثانٍ")
    finally:
        session.close()

    response = client.get("/api/v1/notifications", headers=user["headers"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["unread"] == 2
    # Newest first.
    assert body["notifications"][0]["title"] == "إشعار ثانٍ"
    assert body["notifications"][1]["link"] == "/courses"


def test_mark_read_and_read_all():
    user = register_user()
    session = SessionLocal()
    try:
        service = NotificationService(session)
        created = [service.create(user["id"], TYPE_SYSTEM, f"إشعار {index}") for index in range(3)]
        first_id = created[0].id
    finally:
        session.close()

    count = client.get("/api/v1/notifications/unread-count", headers=user["headers"])
    assert count.json()["unread"] == 3

    read = client.post(f"/api/v1/notifications/{first_id}/read", headers=user["headers"])
    assert read.status_code == 200
    assert read.json()["is_read"] is True
    assert client.get("/api/v1/notifications/unread-count", headers=user["headers"]).json()["unread"] == 2

    everything = client.post("/api/v1/notifications/read-all", headers=user["headers"])
    assert everything.status_code == 200
    assert everything.json()["unread"] == 0
    assert client.get("/api/v1/notifications/unread-count", headers=user["headers"]).json()["unread"] == 0


def test_notifications_are_private_to_their_owner():
    owner = register_user()
    other = register_user()
    session = SessionLocal()
    try:
        notification_id = NotificationService(session).create(owner["id"], TYPE_SYSTEM, "خاص").id
    finally:
        session.close()

    # Another user cannot read or mutate it.
    assert client.get("/api/v1/notifications", headers=other["headers"]).json()["unread"] == 0
    forbidden = client.post(f"/api/v1/notifications/{notification_id}/read", headers=other["headers"])
    assert forbidden.status_code == 404
    assert client.delete(
        f"/api/v1/notifications/{notification_id}", headers=other["headers"]
    ).status_code == 404

    # The owner can delete it.
    removed = client.delete(f"/api/v1/notifications/{notification_id}", headers=owner["headers"])
    assert removed.status_code == 200
    assert client.get("/api/v1/notifications", headers=owner["headers"]).json()["unread"] == 0


def test_unread_only_filter():
    user = register_user()
    session = SessionLocal()
    try:
        service = NotificationService(session)
        first = service.create(user["id"], TYPE_SYSTEM, "مقروء")
        service.create(user["id"], TYPE_SYSTEM, "غير مقروء")
        service.mark_read(first.id, user["id"])
    finally:
        session.close()

    response = client.get("/api/v1/notifications?unread_only=true", headers=user["headers"])
    titles = [item["title"] for item in response.json()["notifications"]]
    assert titles == ["غير مقروء"]


def test_enrollment_notifies_the_teacher():
    teacher = register_user("teacher")
    student = register_user("student")
    course = client.post("/api/v1/courses", json={
        "title": "دورة إشعار التسجيل",
        "price": 0,
        "is_published": True,
    }, headers=teacher["headers"])
    assert course.status_code == 200, course.text

    enrolled = client.post(
        f"/api/v1/courses/{course.json()['id']}/enroll", headers=student["headers"]
    )
    assert enrolled.status_code == 200, enrolled.text

    bell = client.get("/api/v1/notifications", headers=teacher["headers"]).json()
    assert bell["unread"] >= 1
    notification = bell["notifications"][0]
    assert notification["type"] == "course.enrolled"
    assert "دورة إشعار التسجيل" in notification["body"]

    # The student is not notified about their own enrollment.
    assert client.get("/api/v1/notifications", headers=student["headers"]).json()["unread"] == 0


def test_re_enrollment_does_not_notify_twice():
    teacher = register_user("teacher")
    student = register_user("student")
    course = client.post("/api/v1/courses", json={
        "title": "دورة التسجيل المكرر",
        "price": 0,
        "is_published": True,
    }, headers=teacher["headers"]).json()["id"]

    for _ in range(2):
        client.post(f"/api/v1/courses/{course}/enroll", headers=student["headers"])

    assert client.get("/api/v1/notifications", headers=teacher["headers"]).json()["unread"] == 1


def test_parent_link_notifies_student_then_parent():
    student = register_user("student")
    parent = register_user("parent")

    requested = client.post("/api/v1/parents/links", json={
        "student_id": student["id"],
        "relationship": "father",
    }, headers=parent["headers"])
    assert requested.status_code == 201, requested.text
    link_id = requested.json()["id"]

    student_bell = client.get("/api/v1/notifications", headers=student["headers"]).json()
    assert student_bell["unread"] == 1
    assert student_bell["notifications"][0]["type"] == "parent.link"

    accepted = client.post(f"/api/v1/parents/links/{link_id}/accept", headers=student["headers"])
    assert accepted.status_code == 200, accepted.text

    parent_bell = client.get("/api/v1/notifications", headers=parent["headers"]).json()
    assert parent_bell["unread"] == 1
    accepted_notification = parent_bell["notifications"][0]
    assert "المتابعة" in accepted_notification["title"]
    assert "ربط" in accepted_notification["body"]


def test_create_many_deduplicates_recipients():
    user = register_user()
    session = SessionLocal()
    try:
        service = NotificationService(session)
        created = service.create_many(
            [user["id"], user["id"], user["id"]], type=TYPE_SYSTEM, title="مرة واحدة"
        )
    finally:
        session.close()

    assert created == 1
    assert client.get("/api/v1/notifications", headers=user["headers"]).json()["unread"] == 1


def test_create_returns_none_without_a_user():
    session = SessionLocal()
    try:
        assert NotificationService(session).create(0, TYPE_SYSTEM, "بلا مستخدم") is None
        assert NotificationService(session).create(None, TYPE_SYSTEM, "بلا مستخدم") is None
    finally:
        session.close()


# --------------------------------------------------------------------- search
def test_search_requires_authentication():
    assert client.get("/api/v1/search?q=رياضيات").status_code == 401


def test_search_finds_published_courses_and_ignores_drafts():
    teacher = register_user("teacher")
    # A unique marker keeps the test independent from courses other test files
    # publish in the same database.
    term = f"رياضيات{uuid.uuid4().hex[:6]}"
    published = client.post("/api/v1/courses", json={
        "title": f"{term} للصف الثالث",
        "description": "جبر وهندسة",
        "price": 0,
        "is_published": True,
    }, headers=teacher["headers"]).json()["id"]
    client.post("/api/v1/courses", json={
        "title": f"{term} مسودة سرية",
        "price": 0,
        "is_published": False,
    }, headers=teacher["headers"])

    student = register_user("student")
    student_hits = client.get(f"/api/v1/search?q={term}&scope=courses", headers=student["headers"])
    assert student_hits.status_code == 200, student_hits.text
    titles = [hit["title"] for hit in student_hits.json()["results"]]
    assert titles == [f"{term} للصف الثالث"]

    # The owner also finds their own draft.
    owner_hits = client.get(f"/api/v1/search?q={term}&scope=courses", headers=teacher["headers"])
    assert len(owner_hits.json()["results"]) == 2


def test_search_scope_is_validated():
    user = register_user()
    assert client.get("/api/v1/search?q=test&scope=unknown", headers=user["headers"]).status_code == 400


def test_search_needs_at_least_two_characters():
    user = register_user()
    session = SessionLocal()
    try:
        service = SearchService(session)
        user_row = get_user(user["id"])
        assert service.search("a", user_row) == []
    finally:
        session.close()
    assert MIN_QUERY_LENGTH == 2


def test_search_only_returns_the_callers_papers(tmp_path):
    owner = register_user("teacher")
    other = register_user("teacher")

    source = tmp_path / "search_paper.txt"
    source.write_text("بحث خاص", encoding="utf-8")
    for headers, name in ((owner["headers"], "ملزمة بحث المالك"), (other["headers"], "ملزمة بحث الآخر")):
        with source.open("rb") as handle:
            client.post(
                "/api/v1/exam-papers/upload",
                files={"file": (f"{name}.txt", handle, "text/plain")},
                data={"title": name},
                headers=headers,
            )

    owner_hits = client.get("/api/v1/search?q=بحث&scope=papers", headers=owner["headers"])
    titles = [hit["title"] for hit in owner_hits.json()["results"]]
    assert titles == ["ملزمة بحث المالك"]


def test_search_matches_generated_content(tmp_path):
    from app.models.exam_paper import ContentType, PaperContent

    user = register_user("teacher")
    source = tmp_path / "content_search.txt"
    source.write_text("نص الملزمة", encoding="utf-8")
    with source.open("rb") as handle:
        uploaded = client.post(
            "/api/v1/exam-papers/upload",
            files={"file": ("content_search.txt", handle, "text/plain")},
            data={"title": "ملزمة بلا تطابق في العنوان"},
            headers=user["headers"],
        )
    paper_id = uploaded.json()["paper"]["id"]

    # The word only ever exists inside the generated AI content.
    session = SessionLocal()
    try:
        session.add(PaperContent(
            paper_id=paper_id,
            content_type=ContentType.SUMMARY,
            content_data={"text": "يشرح المجموع كلمة السر بشكل مبسط"},
            review_status="pending",
        ))
        session.commit()
    finally:
        session.close()

    hits = client.get("/api/v1/search?q=كلمة&scope=papers", headers=user["headers"])
    assert hits.status_code == 200, hits.text
    found = [hit["title"] for hit in hits.json()["results"]]
    assert found == ["ملزمة بلا تطابق في العنوان"]

    # The snippet explains that the match came from the generated content.
    assert "المحتوى المولّد" in hits.json()["results"][0]["snippet"]


def test_search_result_shape_and_ranking():
    teacher = register_user("teacher")
    # Unique markers so other suites' published courses cannot appear here.
    first_term = f"علوم{uuid.uuid4().hex[:6]}"
    client.post("/api/v1/courses", json={
        "title": first_term,
        "description": "فيزياء وكيمياء",
        "price": 0,
        "is_published": True,
    }, headers=teacher["headers"])
    client.post("/api/v1/courses", json={
        "title": "جغرافية",
        "description": f"{first_term} الأرض",
        "price": 0,
        "is_published": True,
    }, headers=teacher["headers"])

    response = client.get(f"/api/v1/search?q={first_term}", headers=teacher["headers"])
    body = response.json()
    assert body["query"] == first_term
    assert body["scope"] == "all"
    assert body["total"] == len(body["results"]) == 2

    first, second = body["results"]
    # Title match ranks above a description-only match.
    assert first["title"] == first_term
    assert first["link"] == f"/courses/{first['id']}"
    assert first["kind"] == "course"
    assert second["title"] == "جغرافية"


def test_search_treats_wildcards_as_literal_text():
    teacher = register_user("teacher")
    client.post("/api/v1/courses", json={
        "title": "مادة بنسبة 100%",
        "description": "اختبار",
        "price": 0,
        "is_published": True,
    }, headers=teacher["headers"])

    # The % must be matched literally, so only the course that really contains
    # it comes back instead of every published course.
    response = client.get("/api/v1/search?q=100%25", headers=teacher["headers"])
    assert response.status_code == 200
    titles = [hit["title"] for hit in response.json()["results"]]
    assert titles == ["مادة بنسبة 100%"]


def test_like_pattern_escapes_user_wildcards():
    from app.services.search_service import LIKE_ESCAPE, _like_pattern

    assert _like_pattern("100%") == f"%100{LIKE_ESCAPE}%%"
    assert _like_pattern("a_b") == f"%a{LIKE_ESCAPE}_b%"
    assert _like_pattern(f"x{LIKE_ESCAPE}y") == f"%x{LIKE_ESCAPE * 2}y%"


@pytest.mark.parametrize("scope", ["all", "courses", "papers"])
def test_search_accepts_every_scope(scope: str):
    user = register_user()
    response = client.get(f"/api/v1/search?q=منصة&scope={scope}", headers=user["headers"])
    assert response.status_code == 200
    assert response.json()["scope"] == scope
