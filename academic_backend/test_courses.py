import sys
import os
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mktemp(suffix='.db')}"

from fastapi.testclient import TestClient
from app.main import app
from app.core.database import init_db

client = TestClient(app)
init_db()


def test_course_workflow():
    # Admin accounts must not be creatable through public registration.
    resp = client.post("/api/v1/auth/register", json={
        "username": "admin_attempt",
        "email": "admin-attempt@test.com",
        "password": "secret123",
        "role": "admin",
    })
    assert resp.status_code == 422, f"Admin registration should be rejected, got {resp.status_code}"
    print("[OK] Public admin registration rejected")

    # Register an instructor
    resp = client.post("/api/v1/auth/register", json={
        "username": "teacher1",
        "email": "teacher1@test.com",
        "password": "secret123",
        "full_name": "مدرس تجريبي",
        "role": "teacher",
    })
    assert resp.status_code == 200, f"Register failed: {resp.text}"
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("[OK] Registered teacher")

    # Register a student (no courses ownership)
    resp = client.post("/api/v1/auth/register", json={
        "username": "student1",
        "email": "student1@test.com",
        "password": "secret123",
        "role": "student",
    })
    assert resp.status_code == 200
    student_headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    print("[OK] Registered student")

    # Unauthenticated create must be rejected
    resp = client.post("/api/v1/courses", json={"title": "Hack", "is_published": False})
    assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"
    print("[OK] Unauthenticated course create rejected (401)")

    # Create course (draft)
    resp = client.post("/api/v1/courses", json={
        "title": "رياضيات الصف السادس",
        "description": "دورة كاملة",
        "category": "رياضيات",
        "level": "intermediate",
        "price": 0,
        "is_published": False,
    }, headers=headers)
    assert resp.status_code == 200, f"Create failed: {resp.text}"
    course = resp.json()
    course_id = course["id"]
    assert course["instructor_id"] is not None
    assert course["is_published"] is False
    print(f"[OK] Created draft course id={course_id}")

    # Public list should NOT include unpublished draft
    resp = client.get("/api/v1/courses")
    assert resp.status_code == 200
    assert all(c["id"] != course_id for c in resp.json()), "Draft should not appear publicly"
    print("[OK] Draft hidden from public list")

    # Mine-only list (teacher) should include it
    resp = client.get("/api/v1/courses?mine_only=true", headers=headers)
    assert resp.status_code == 200
    assert any(c["id"] == course_id for c in resp.json())
    print("[OK] Teacher sees own draft in mine_only")

    # Student must not see draft in mine_only
    resp = client.get("/api/v1/courses?mine_only=true", headers=student_headers)
    assert all(c["id"] != course_id for c in resp.json()), "Student should not see other's draft"
    print("[OK] Student does not see other's draft")

    # Add lesson with video URL
    resp = client.post(f"/api/v1/courses/{course_id}/lessons", json={
        "title": "الدرس الأول - الجبر",
        "description": "مقدمة في الجبر",
        "video_url": "https://www.youtube.com/watch?v=abc123xyz",
        "video_type": "link",
        "order": 1,
        "is_free": True,
    }, headers=headers)
    assert resp.status_code == 200, f"Add lesson failed: {resp.text}"
    lesson = resp.json()
    lesson_id = lesson["id"]
    assert lesson["video_url"] == "https://www.youtube.com/watch?v=abc123xyz"
    print(f"[OK] Added lesson id={lesson_id}")

    # Student cannot add lessons
    resp = client.post(f"/api/v1/courses/{course_id}/lessons", json={"title": "hack"}, headers=student_headers)
    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}"
    print("[OK] Student denied adding lesson (403)")

    # Update lesson
    resp = client.patch(f"/api/v1/courses/{course_id}/lessons/{lesson_id}", json={"title": "الدرس الأول - مقدمة الجبر"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["title"] == "الدرس الأول - مقدمة الجبر"
    print("[OK] Updated lesson")

    # Course detail includes lessons
    resp = client.get(f"/api/v1/courses/{course_id}")
    assert resp.status_code == 200
    assert len(resp.json()["lessons"]) == 1
    print("[OK] Course detail returns lessons")

    # Publish course
    resp = client.patch(f"/api/v1/courses/{course_id}", json={"is_published": True}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["is_published"] is True
    print("[OK] Published course")

    # Now public list includes it
    resp = client.get("/api/v1/courses")
    assert any(c["id"] == course_id for c in resp.json())
    print("[OK] Published course visible publicly")

    # Delete lesson
    resp = client.delete(f"/api/v1/courses/{course_id}/lessons/{lesson_id}", headers=headers)
    assert resp.status_code == 200
    print("[OK] Deleted lesson")

    # Delete course
    resp = client.delete(f"/api/v1/courses/{course_id}", headers=headers)
    assert resp.status_code == 200
    resp = client.get(f"/api/v1/courses/{course_id}")
    assert resp.status_code == 404
    print("[OK] Deleted course")

    print("\n=== ALL COURSE TESTS PASSED ===")


if __name__ == "__main__":
    test_course_workflow()
