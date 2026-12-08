"""Background job queue tests: Celery selection, fallback and the async path.

Celery and Redis are not available in this environment, so these tests cover the
fallback queue, the eager task entry point and the health payload.
"""
import os
import sys
import tempfile
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mktemp(suffix='.db')}"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-that-is-long-enough-for-tests-123456"
# No broker on purpose: the app must fall back to in-process asyncio tasks.

from fastapi.testclient import TestClient  # noqa: E402

from app.core.celery_app import celery_available, celery_status, get_celery_app  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.database import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services import processing_tasks  # noqa: E402
from app.services.processing_tasks import (  # noqa: E402
    cancel_background_tasks,
    queue_info,
    schedule_paper_processing,
)

client = TestClient(app)
init_db()


def register_user(role: str = "teacher") -> dict:
    suffix = uuid.uuid4().hex[:10]
    response = client.post("/api/v1/auth/register", json={
        "username": f"queue_{suffix}",
        "email": f"queue_{suffix}@example.com",
        "password": "secret123",
        "role": role,
    })
    assert response.status_code == 200, response.text
    return {"headers": {"Authorization": f"Bearer {response.json()['access_token']}"}}


def upload_paper(headers: dict, tmp_path, name: str = "queue_paper") -> int:
    source = tmp_path / f"{name}.txt"
    source.write_text("ملزمة اختبارية للمهام الخلفية", encoding="utf-8")
    with source.open("rb") as handle:
        response = client.post(
            "/api/v1/exam-papers/upload",
            files={"file": (f"{name}.txt", handle, "text/plain")},
            data={"title": name},
            headers=headers,
        )
    assert response.status_code == 200, response.text
    return response.json()["paper"]["id"]


def test_celery_is_disabled_without_a_broker():
    assert settings.CELERY_BROKER_URL.strip() == ""
    assert celery_available() is False
    assert get_celery_app() is None

    status = celery_status()
    assert status["broker_configured"] is False
    assert status["reason"]


def test_queue_info_reports_the_fallback():
    info = queue_info()
    assert info["queue"] == "asyncio"
    assert info["durable"] is False
    assert info["celery"]["available"] is False


def test_task_module_exposes_a_callable_sync_entry_point():
    from app.tasks.paper_tasks import process_paper, process_paper_sync

    # With no broker there is no Celery task, but the blocking entry point that
    # a worker would call is still importable and reusable.
    assert process_paper is None
    assert callable(process_paper_sync)


def test_health_endpoint_exposes_the_queue():
    response = client.get("/health")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["queue"]["queue"] in {"asyncio", "celery"}
    assert "durable" in body["queue"]


def test_processing_request_reports_the_queue_and_runs_the_job(tmp_path):
    user = register_user()
    paper_id = upload_paper(user["headers"], tmp_path)

    queued = client.post(
        f"/api/v1/exam-papers/{paper_id}/process",
        json={"paper_id": paper_id, "content_types": ["summary"]},
        headers=user["headers"],
    )
    assert queued.status_code == 200, queued.text
    body = queued.json()
    assert body["queue"] == "asyncio"
    assert body["job_id"] is None
    # The response mirrors the paper status, which is claimed before queuing.
    assert body["status"] == "processing"

    # The in-process job runs right after the response is returned.
    deadline = time.time() + 20
    status = "queued"
    while time.time() < deadline and status in {"queued", "processing"}:
        time.sleep(0.3)
        status = client.get(
            f"/api/v1/exam-papers/{paper_id}", headers=user["headers"]
        ).json()["status"]

    assert status in {"completed", "failed"}, status

    logs = client.get(
        f"/api/v1/exam-papers/{paper_id}/logs", headers=user["headers"]
    )
    assert logs.status_code == 200
    entries = logs.json()
    assert any(entry["status"] == "queued" for entry in entries)
    assert any(entry["step"] == "text_extraction" for entry in entries)


def test_schedule_returns_a_job_handle():
    # A missing paper is fine: dispatch must not raise in the request path.
    handle = schedule_paper_processing(999_999, ["summary"])
    assert handle.queue == "asyncio"
    assert handle.job_id is None
    assert handle.as_dict() == {"queue": "asyncio", "job_id": None}


def test_cancel_background_tasks_is_safe_when_idle():
    import asyncio

    asyncio.run(cancel_background_tasks())


def test_module_exposes_expected_public_helpers():
    for name in ("schedule_paper_processing", "cancel_background_tasks", "queue_info", "JobHandle"):
        assert hasattr(processing_tasks, name), name
