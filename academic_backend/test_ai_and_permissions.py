import json
import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest
import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mktemp(suffix='.db')}"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-that-is-long-enough-for-tests-123456"
os.environ["AI_SERVICE_PROVIDER"] = "llama_cpp"
os.environ["AI_SERVICE_URL"] = "http://127.0.0.1:8080"

from fastapi.testclient import TestClient
from app.core.config import settings
from app.core.database import init_db, check_database_connection
from app.main import app
from app.services.ai_service import AIService

client = TestClient(app)
init_db()


def test_data_paths_are_stable_and_absolute():
    assert Path(settings.UPLOAD_DIR).is_absolute()
    assert settings.DATABASE_URL.startswith("sqlite:///")


def test_production_database_and_engine_options():
    """PostgreSQL URLs gain a driver and a pre-ping pool; SQLite stays local."""
    from app.core.config import _database_engine, _stable_database_url

    assert _stable_database_url("postgres://u:p@db:5432/app") == "postgresql://u:p@db:5432/app"
    assert _database_engine("postgresql://u:p@db:5432/app") == "postgresql+psycopg2://u:p@db:5432/app"
    assert _database_engine("sqlite:///academic.db") == "sqlite:///academic.db"
    assert _database_engine("postgresql+asyncpg://u:p@db/app") == "postgresql+asyncpg://u:p@db/app"

    sqlite_options = settings.engine_options()
    assert settings.IS_SQLITE is True
    assert settings.IS_POSTGRES is False
    assert sqlite_options["connect_args"]["check_same_thread"] is False
    assert "pool_pre_ping" not in sqlite_options

    postgres_settings = settings.model_copy(update={
        "DATABASE_URL": "postgresql://u:p@db:5432/app",
    })
    postgres_options = postgres_settings.engine_options()
    assert postgres_options["pool_pre_ping"] is True
    assert postgres_options["pool_size"] == settings.DB_POOL_SIZE
    assert postgres_options["max_overflow"] == settings.DB_MAX_OVERFLOW
    assert postgres_options["connect_args"]["connect_timeout"] == settings.DB_CONNECT_TIMEOUT

    assert settings.ACCESS_TOKEN_EXPIRE_MINUTES > 0
    assert check_database_connection() is True


def test_health_endpoint_reports_database_status():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["database"] == "ok"
    assert response.json()["environment"]


def register_user(role: str = "student") -> dict:
    suffix = uuid.uuid4().hex[:10]
    response = client.post("/api/v1/auth/register", json={
        "username": f"user_{suffix}",
        "email": f"{suffix}@example.com",
        "password": "secret123",
        "role": role,
    })
    assert response.status_code == 200, response.text
    data = response.json()
    return {
        "id": data["user_id"],
        "token": data["access_token"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


def test_paper_access_is_owner_or_admin_only(tmp_path):
    owner = register_user("teacher")
    other_user = register_user("student")
    source = tmp_path / "permissions.txt"
    source.write_text("محتوى خاص بالمالك", encoding="utf-8")

    with source.open("rb") as file_handle:
        response = client.post(
            "/api/v1/exam-papers/upload",
            files={"file": ("permissions.txt", file_handle, "text/plain")},
            data={"title": "ملزمة خاصة"},
            headers=owner["headers"],
        )
    assert response.status_code == 200, response.text
    paper_id = response.json()["paper"]["id"]

    assert client.get("/api/v1/exam-papers").status_code == 401
    assert any(
        paper["id"] == paper_id
        for paper in client.get("/api/v1/exam-papers", headers=owner["headers"]).json()
    )
    assert all(
        paper["id"] != paper_id
        for paper in client.get("/api/v1/exam-papers", headers=other_user["headers"]).json()
    )

    for path in [
        f"/api/v1/exam-papers/{paper_id}",
        f"/api/v1/exam-papers/{paper_id}/contents",
        f"/api/v1/exam-papers/{paper_id}/attempts",
    ]:
        assert client.get(path, headers=other_user["headers"]).status_code == 403

    response = client.post(
        f"/api/v1/exam-papers/{paper_id}/process",
        json={"paper_id": paper_id, "content_types": ["summary"]},
        headers=other_user["headers"],
    )
    assert response.status_code == 403


def test_course_enrollment_and_lesson_progress():
    teacher = register_user("teacher")
    student = register_user("student")
    course_response = client.post("/api/v1/courses", json={
        "title": "دورة التقدم",
        "is_published": True,
    }, headers=teacher["headers"])
    assert course_response.status_code == 200
    course_id = course_response.json()["id"]

    lesson_response = client.post(f"/api/v1/courses/{course_id}/lessons", json={
        "title": "الدرس الأول",
    }, headers=teacher["headers"])
    assert lesson_response.status_code == 200
    lesson_id = lesson_response.json()["id"]

    enroll_response = client.post(
        f"/api/v1/courses/{course_id}/enroll",
        headers=student["headers"],
    )
    assert enroll_response.status_code == 200, enroll_response.text
    assert enroll_response.json()["progress_percent"] == 0

    progress_response = client.post(
        f"/api/v1/courses/{course_id}/lessons/{lesson_id}/progress",
        json={
            "progress_percent": 100,
            "last_position_seconds": 320,
            "watch_time_seconds": 330,
            "completed": True,
        },
        headers=student["headers"],
    )
    assert progress_response.status_code == 200, progress_response.text
    assert progress_response.json()["completed"] is True

    my_progress = client.get(
        f"/api/v1/courses/{course_id}/progress",
        headers=student["headers"],
    )
    assert my_progress.status_code == 200
    assert my_progress.json()["progress_percent"] == 100
    assert my_progress.json()["completed_lessons"] == 1

    report = client.get(
        f"/api/v1/courses/{course_id}/report",
        headers=student["headers"],
    )
    assert report.status_code == 200
    assert report.json()["total_lessons"] == 1
    assert report.json()["lessons"][0]["completed"] is True

    owner_progress = client.get(
        f"/api/v1/courses/{course_id}/enrollments",
        headers=teacher["headers"],
    )
    assert owner_progress.status_code == 200
    assert any(item["student_id"] for item in owner_progress.json())

    assert client.delete(
        f"/api/v1/courses/{course_id}",
        headers=teacher["headers"],
    ).status_code == 200


def test_parent_link_requires_student_acceptance():
    parent = register_user("parent")
    student = register_user("student")

    link_response = client.post(
        "/api/v1/parents/links",
        json={"student_id": student["id"], "relationship": "أم"},
        headers=parent["headers"],
    )
    assert link_response.status_code == 201, link_response.text
    assert link_response.json()["status"] == "pending"
    link_id = link_response.json()["id"]

    requests = client.get("/api/v1/parents/requests", headers=student["headers"])
    assert requests.status_code == 200
    assert any(item["id"] == link_id for item in requests.json())

    accept_response = client.post(
        f"/api/v1/parents/links/{link_id}/accept",
        headers=student["headers"],
    )
    assert accept_response.status_code == 200
    assert accept_response.json()["status"] == "active"

    children = client.get("/api/v1/parents/children", headers=parent["headers"])
    assert children.status_code == 200
    assert any(item["student_id"] == student["id"] for item in children.json())


def test_parent_progress_report_overview_csv_and_print():
    teacher = register_user("teacher")
    student = register_user("student")
    parent = register_user("parent")
    other_parent = register_user("parent")

    course_response = client.post("/api/v1/courses", json={
        "title": "دورة تقرير ولي الأمر",
        "category": "رياضيات",
        "is_published": True,
    }, headers=teacher["headers"])
    assert course_response.status_code == 200, course_response.text
    course_id = course_response.json()["id"]

    lesson_response = client.post(f"/api/v1/courses/{course_id}/lessons", json={
        "title": "درس فيثاغورس",
    }, headers=teacher["headers"])
    assert lesson_response.status_code == 200
    lesson_id = lesson_response.json()["id"]

    assert client.post(
        f"/api/v1/courses/{course_id}/enroll",
        headers=student["headers"],
    ).status_code == 200
    assert client.post(
        f"/api/v1/courses/{course_id}/lessons/{lesson_id}/progress",
        json={"progress_percent": 100, "watch_time_seconds": 600, "completed": True},
        headers=student["headers"],
    ).status_code == 200

    link_response = client.post(
        "/api/v1/parents/links",
        json={"student_id": student["id"], "relationship": "أم"},
        headers=parent["headers"],
    )
    assert link_response.status_code == 201, link_response.text
    assert client.post(
        f"/api/v1/parents/links/{link_response.json()['id']}/accept",
        headers=student["headers"],
    ).status_code == 200

    # A different parent must not see the report.
    assert client.get(
        f"/api/v1/parents/children/{student['id']}/report",
        headers=other_parent["headers"],
    ).status_code == 403

    overview = client.get("/api/v1/parents/overview", headers=parent["headers"])
    assert overview.status_code == 200, overview.text
    assert overview.json()["children_count"] == 1
    assert overview.json()["total_courses"] == 1
    assert overview.json()["average_progress"] == 100

    report = client.get(
        f"/api/v1/parents/children/{student['id']}/report",
        headers=parent["headers"],
    )
    assert report.status_code == 200, report.text
    body = report.json()
    assert body["student"]["id"] == student["id"]
    assert body["relationship"] == "أم"
    assert body["total_courses"] == 1
    assert body["total_completed_lessons"] == 1
    assert body["courses"][0]["course_title"] == "دورة تقرير ولي الأمر"
    assert body["courses"][0]["progress_percent"] == 100
    assert body["courses"][0]["instructor_name"] is not None

    csv_response = client.get(
        f"/api/v1/parents/children/{student['id']}/report.csv",
        headers=parent["headers"],
    )
    assert csv_response.status_code == 200
    assert "text/csv" in csv_response.headers["content-type"]
    assert "دورة تقرير ولي الأمر" in csv_response.text

    print_response = client.get(
        f"/api/v1/parents/children/{student['id']}/report/print",
        headers=parent["headers"],
    )
    assert print_response.status_code == 200
    assert "text/html" in print_response.headers["content-type"]
    assert "تقرير تقدم الطالب" in print_response.text
    assert "window.print()" in print_response.text


def test_teacher_analytics_are_limited_to_course_owner():
    teacher = register_user("teacher")
    other_teacher = register_user("teacher")
    student = register_user("student")

    course_response = client.post("/api/v1/courses", json={
        "title": "دورة إحصائيات المعلم",
        "is_published": True,
    }, headers=teacher["headers"])
    assert course_response.status_code == 200, course_response.text
    course_id = course_response.json()["id"]

    lesson_response = client.post(f"/api/v1/courses/{course_id}/lessons", json={
        "title": "درس أول",
    }, headers=teacher["headers"])
    assert lesson_response.status_code == 200
    lesson_id = lesson_response.json()["id"]

    assert client.post(
        f"/api/v1/courses/{course_id}/enroll",
        headers=student["headers"],
    ).status_code == 200
    assert client.post(
        f"/api/v1/courses/{course_id}/lessons/{lesson_id}/progress",
        json={"progress_percent": 100, "watch_time_seconds": 120, "completed": True},
        headers=student["headers"],
    ).status_code == 200

    analytics = client.get(
        f"/api/v1/courses/{course_id}/analytics",
        headers=teacher["headers"],
    )
    assert analytics.status_code == 200, analytics.text
    body = analytics.json()
    assert body["course_title"] == "دورة إحصائيات المعلم"
    assert body["total_lessons"] == 1
    assert body["total_enrollments"] == 1
    assert body["completed_enrollments"] == 1
    assert body["average_progress"] == 100
    assert body["total_completed_lessons"] == 1
    assert body["students"][0]["student_id"] == student["id"]
    assert body["students"][0]["progress_percent"] == 100

    # Another teacher must not read the analytics of a course they do not own.
    assert client.get(
        f"/api/v1/courses/{course_id}/analytics",
        headers=other_teacher["headers"],
    ).status_code == 403

    overview = client.get("/api/v1/courses/analytics/overview", headers=teacher["headers"])
    assert overview.status_code == 200, overview.text
    overview_body = overview.json()
    assert overview_body["total_courses"] >= 1
    assert overview_body["total_students"] >= 1
    assert any(
        item["course_id"] == course_id
        for item in overview_body["courses"]
    )

    # Students are not allowed to use the teacher overview.
    assert client.get(
        "/api/v1/courses/analytics/overview",
        headers=student["headers"],
    ).status_code == 403


def test_ai_content_requires_human_review_before_approval(tmp_path):
    """AI content starts as pending and can be approved, rejected or edited."""
    owner = register_user("teacher")
    other_user = register_user("student")
    source = tmp_path / "review.txt"
    source.write_text("ملزمة مراجعة المحتوى\nالجبر فرع من الرياضيات.", encoding="utf-8")

    with source.open("rb") as handle:
        upload = client.post(
            "/api/v1/exam-papers/upload",
            files={"file": ("review.txt", handle, "text/plain")},
            data={"title": "ملزمة المراجعة"},
            headers=owner["headers"],
        )
    assert upload.status_code == 200, upload.text
    paper_id = upload.json()["paper"]["id"]

    # Insert one AI content block directly to keep the test fast and offline.
    from app.core.database import SessionLocal
    from app.models.exam_paper import ContentType, PaperContent, ReviewStatus

    session = SessionLocal()
    try:
        content = PaperContent(
            paper_id=paper_id,
            content_type=ContentType.SUMMARY,
            content_data={"summary": "ملخص مولّد", "key_points": ["نقطة"]},
            ai_content_data={"summary": "ملخص مولّد", "key_points": ["نقطة"]},
            review_status=ReviewStatus.PENDING,
        )
        session.add(content)
        session.commit()
        session.refresh(content)
        content_id = content.id
    finally:
        session.close()

    listed = client.get(f"/api/v1/exam-papers/{paper_id}/contents", headers=owner["headers"])
    assert listed.status_code == 200
    assert listed.json()[0]["review_status"] == "pending"

    pending = client.get(
        f"/api/v1/exam-papers/{paper_id}/reviews/pending",
        headers=owner["headers"],
    )
    assert pending.status_code == 200
    assert any(item["id"] == content_id for item in pending.json())

    # Non-owner cannot review.
    assert client.post(
        f"/api/v1/exam-papers/contents/{content_id}/approve",
        json={},
        headers=other_user["headers"],
    ).status_code == 403

    # Rejecting without a reason is rejected by the API.
    assert client.post(
        f"/api/v1/exam-papers/contents/{content_id}/reject",
        json={},
        headers=owner["headers"],
    ).status_code == 400

    rejected = client.post(
        f"/api/v1/exam-papers/contents/{content_id}/reject",
        json={"note": "المحتوى ناقص"},
        headers=owner["headers"],
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["review_status"] == "rejected"
    assert rejected.json()["review_note"] == "المحتوى ناقص"
    assert rejected.json()["reviewed_by"] == owner["id"]

    edited = client.put(
        f"/api/v1/exam-papers/contents/{content_id}",
        json={
            "content_data": {"summary": "ملخص معدّل يدوياً", "key_points": ["نقطة"]},
            "note": "تم التصحيح",
        },
        headers=owner["headers"],
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["review_status"] == "edited"
    assert edited.json()["content_data"]["summary"] == "ملخص معدّل يدوياً"
    assert edited.json()["ai_content_data"]["summary"] == "ملخص مولّد"

    approved = client.post(
        f"/api/v1/exam-papers/contents/{content_id}/approve",
        json={"note": "جاهز للنشر"},
        headers=owner["headers"],
    )
    assert approved.status_code == 200
    assert approved.json()["review_status"] == "approved"
    assert approved.json()["reviewed_at"] is not None

    pending_after = client.get(
        f"/api/v1/exam-papers/{paper_id}/reviews/pending",
        headers=owner["headers"],
    )
    assert all(item["id"] != content_id for item in pending_after.json())


@pytest.mark.asyncio
async def test_llama_cpp_adapter_uses_chat_completions_contract():
    service = AIService()
    original_client = service.client
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        # `httpx.Request` has no `.json()` helper; the body is raw bytes.
        captured["payload"] = json.loads(request.content)
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "إجابة محلية"}}]
        })

    service.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        result = await service._call_ai("اشرح الاختصارات", max_tokens=123)
        assert result == "إجابة محلية"
        assert captured["url"].endswith("/v1/chat/completions")
        assert captured["payload"]["model"] == "qwen2.5"
        assert captured["payload"]["messages"][0]["content"] == "اشرح الاختصارات"
        assert captured["payload"]["max_tokens"] == 123
        assert captured["payload"]["stream"] is False
    finally:
        await service.client.aclose()
        await original_client.aclose()


def test_teacher_can_upload_a_recorded_lesson_video():
    teacher = register_user("teacher")
    course_response = client.post("/api/v1/courses", json={
        "title": "دورة الفيديو",
        "is_published": False,
    }, headers=teacher["headers"])
    assert course_response.status_code == 200, course_response.text
    course_id = course_response.json()["id"]

    lesson_response = client.post(f"/api/v1/courses/{course_id}/lessons", json={
        "title": "درس مسجل",
        "video_type": "link",
    }, headers=teacher["headers"])
    assert lesson_response.status_code == 200, lesson_response.text
    lesson_id = lesson_response.json()["id"]

    video_response = client.post(
        f"/api/v1/courses/{course_id}/lessons/{lesson_id}/video",
        files={"file": ("lesson.mp4", b"fake-video-content", "video/mp4")},
        headers=teacher["headers"],
    )
    assert video_response.status_code == 200, video_response.text
    lesson = video_response.json()
    assert lesson["video_type"] == "upload"
    assert lesson["video_url"].startswith("/uploads/videos/")

    delete_response = client.delete(
        f"/api/v1/courses/{course_id}",
        headers=teacher["headers"],
    )
    assert delete_response.status_code == 200


@pytest.mark.asyncio
async def test_ai_content_contracts_are_normalized():
    service = AIService()
    try:
        mind_map = service._normalize_mind_map({
            "name": "الرياضيات",
            "branches": [{"label": "الجبر", "children": [{"title": "المعادلات"}]}],
        })
        assert mind_map == {
            "central_topic": "الرياضيات",
            "branches": [{
                "name": "الجبر",
                "children": [{"name": "المعادلات", "children": []}],
            }],
        }

        questions = service._normalize_quiz_questions([
            {
                "type": "multiple_choice",
                "question": "2 + 2؟",
                "options": ["3", "4"],
                "answer": "4",
            },
            {
                "type": "short",
                "question": "عاصمة مصر؟",
                "model": "القاهرة",
            },
        ])
        assert questions[0]["type"] == "mcq"
        assert questions[0]["answer"] == "4"
        assert questions[1]["type"] == "short"
        assert questions[1]["answer"] == "القاهرة"
        assert questions[1]["keywords"] == []
    finally:
        await service.client.aclose()


@pytest.mark.asyncio
async def test_quiz_grading_for_objective_questions():
    service = AIService()
    try:
        result = await service.grade_quiz(
            [
                {
                    "type": "mcq",
                    "question": "2 + 2 = ؟",
                    "options": ["3", "4", "5"],
                    "answer": "4",
                },
                {
                    "type": "true_false",
                    "question": "المربع له أربعة أضلاع.",
                    "answer": True,
                },
            ],
            [{"index": 0, "answer": "4"}, {"index": 1, "answer": True}],
        )
        assert result["score"] == 2
        assert result["total"] == 2
        assert result["passed"] is True
        assert all(item["correct"] for item in result["results"])
    finally:
        await service.client.aclose()


@pytest.mark.asyncio
async def test_short_answer_uses_lexical_fallback_when_ai_fails(monkeypatch):
    service = AIService()

    async def fail_call(*args, **kwargs):
        raise RuntimeError("AI unavailable")

    monkeypatch.setattr(service, "_call_ai", fail_call)
    try:
        result = await service.grade_short_answer(
            "ما عاصمة مصر؟",
            "القاهرة",
            "القاهرة",
        )
        assert result["correct"] is True
        assert result["score"] == 1.0
    finally:
        await service.client.aclose()
