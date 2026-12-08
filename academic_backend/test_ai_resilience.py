"""AI provider failure-path tests.

These cover the production behaviour of `AIService._call_ai`: transient failures
are retried, permanent ones fail fast, and an unreachable provider raises
`AIServiceError` instead of storing a placeholder answer.
"""
import asyncio
import json
import os
import sys
import tempfile
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mktemp(suffix='.db')}"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-that-is-long-enough-for-tests-123456"

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import Settings, settings  # noqa: E402
from app.core.database import init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.ai_service import (  # noqa: E402
    AIService,
    AIServiceError,
    RETRYABLE_STATUS_CODES,
)
from app.services.ai_service import ai_service as global_ai_service  # noqa: E402
from app.tasks.paper_tasks import _is_retryable  # noqa: E402

client = TestClient(app)
init_db()

OPENAI_URL = "http://ai.test:8080/v1/chat/completions"


def make_service(handler) -> AIService:
    """Build an isolated service backed by a mock transport."""
    service = AIService(transport=httpx.MockTransport(handler))
    return service


def chat_response(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def set_simulation(monkeypatch, allowed: bool) -> None:
    """Force the derived `AI_SIMULATION_ALLOWED` flag on the shared settings.

    The flag is a read-only property, so the property itself is patched instead
    of the instance attribute.
    """
    monkeypatch.setattr(
        Settings, "AI_SIMULATION_ALLOWED", property(lambda self: allowed), raising=False
    )


def no_simulation(monkeypatch) -> None:
    set_simulation(monkeypatch, False)


def test_retry_recovers_from_a_transient_server_error(monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(503, text="model is loading")
        return chat_response("النتيجة النهائية")

    monkeypatch.setattr(settings, "AI_MAX_RETRIES", 2)
    monkeypatch.setattr(settings, "AI_RETRY_BACKOFF_SECONDS", 0.0)
    no_simulation(monkeypatch)

    service = make_service(handler)
    service.base_url = OPENAI_URL
    service.provider = "llama_cpp"
    try:
        assert asyncio.run(service._call_ai("لخّص", max_tokens=10)) == "النتيجة النهائية"
    finally:
        asyncio.run(service.close())
    assert len(calls) == 2


def test_permanent_http_error_is_not_retried(monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(401, text="invalid api key")

    monkeypatch.setattr(settings, "AI_MAX_RETRIES", 3)
    monkeypatch.setattr(settings, "AI_RETRY_BACKOFF_SECONDS", 0.0)
    no_simulation(monkeypatch)

    service = make_service(handler)
    service.base_url = OPENAI_URL
    try:
        with pytest.raises(AIServiceError) as failure:
            asyncio.run(service._call_ai("لخّص"))
    finally:
        asyncio.run(service.close())

    assert failure.value.status_code == 401
    assert failure.value.retryable is False
    assert len(calls) == 1


def test_connection_failures_are_retried_then_raised(monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise httpx.ConnectError("connection refused", request=request)

    monkeypatch.setattr(settings, "AI_MAX_RETRIES", 1)
    monkeypatch.setattr(settings, "AI_RETRY_BACKOFF_SECONDS", 0.0)
    no_simulation(monkeypatch)

    service = make_service(handler)
    service.base_url = OPENAI_URL
    try:
        with pytest.raises(AIServiceError) as failure:
            asyncio.run(service._call_ai("لخّص"))
    finally:
        asyncio.run(service.close())

    assert failure.value.retryable is True
    assert len(calls) == 2  # the first attempt plus one retry


def test_placeholder_response_only_outside_production(monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise httpx.ReadTimeout("timed out", request=request)

    monkeypatch.setattr(settings, "AI_MAX_RETRIES", 3)
    monkeypatch.setattr(settings, "AI_RETRY_BACKOFF_SECONDS", 5.0)
    set_simulation(monkeypatch, True)

    service = make_service(handler)
    service.base_url = OPENAI_URL
    try:
        simulated = asyncio.run(service._call_ai("لخّص"))
    finally:
        asyncio.run(service.close())

    assert simulated.startswith("[AI Response Simulation]")
    # No point in retrying when a placeholder is returned anyway.
    assert len(calls) == 1


def test_status_without_choices_is_an_error(monkeypatch):
    no_simulation(monkeypatch)
    monkeypatch.setattr(settings, "AI_MAX_RETRIES", 0)

    service = make_service(lambda request: httpx.Response(200, json={"error": "no model"}))
    service.base_url = OPENAI_URL
    try:
        with pytest.raises(AIServiceError):
            asyncio.run(service._call_ai("لخّص"))
    finally:
        asyncio.run(service.close())


def test_non_json_body_is_an_error(monkeypatch):
    no_simulation(monkeypatch)
    monkeypatch.setattr(settings, "AI_MAX_RETRIES", 0)

    service = make_service(lambda request: httpx.Response(200, text="<html>oops</html>"))
    service.base_url = OPENAI_URL
    try:
        with pytest.raises(AIServiceError) as failure:
            asyncio.run(service._call_ai("لخّص"))
    finally:
        asyncio.run(service.close())
    assert failure.value.retryable is False


def test_generic_provider_shape_is_still_supported(monkeypatch):
    no_simulation(monkeypatch)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/generate"
        return httpx.Response(200, json={"text": "نص مولّد"})

    service = make_service(handler)
    service.base_url = "http://ai.test:8080"
    service.provider = "ollama"
    try:
        assert asyncio.run(service._call_ai("لخّص")) == "نص مولّد"
    finally:
        asyncio.run(service.close())


def test_retryable_status_codes_cover_server_faults():
    assert {429, 500, 502, 503, 504} <= set(RETRYABLE_STATUS_CODES)
    assert 400 not in RETRYABLE_STATUS_CODES
    assert 401 not in RETRYABLE_STATUS_CODES


def test_simulation_is_disabled_in_production():
    production = Settings(ENVIRONMENT="production", AI_ALLOW_SIMULATED_RESPONSE=None)
    assert production.AI_SIMULATION_ALLOWED is False
    # Even an explicit opt-in cannot re-enable placeholders in production.
    forced = Settings(ENVIRONMENT="production", AI_ALLOW_SIMULATED_RESPONSE=True)
    assert forced.AI_SIMULATION_ALLOWED is False
    development = Settings(ENVIRONMENT="development", AI_ALLOW_SIMULATED_RESPONSE=None)
    assert development.AI_SIMULATION_ALLOWED is True
    opted_out = Settings(ENVIRONMENT="development", AI_ALLOW_SIMULATED_RESPONSE=False)
    assert opted_out.AI_SIMULATION_ALLOWED is False


def test_process_paper_content_raises_when_a_generator_failed(monkeypatch):
    no_simulation(monkeypatch)

    service = make_service(lambda request: chat_response("محتوى"))
    service.base_url = OPENAI_URL

    async def broken_summary(text, language="ar"):
        return {"summary": "", "key_points": [], "error": "provider exploded"}

    monkeypatch.setattr(service, "generate_summary", broken_summary)
    try:
        with pytest.raises(AIServiceError) as failure:
            asyncio.run(service.process_paper_content("نص", ["summary", "flashcards"]))
    finally:
        asyncio.run(service.close())

    assert "summary" in str(failure.value)
    assert failure.value.retryable is True


def test_process_paper_content_returns_results_on_success(monkeypatch):
    no_simulation(monkeypatch)

    service = make_service(lambda request: chat_response(json.dumps([{"front": "س", "back": "ج"}], ensure_ascii=False)))
    service.base_url = OPENAI_URL
    try:
        results = asyncio.run(service.process_paper_content("نص", ["flashcards"]))
    finally:
        asyncio.run(service.close())
    assert results["flashcards"]["cards"] == [{"front": "س", "back": "ج"}]


def test_short_answer_grading_falls_back_and_reports_the_source(monkeypatch):
    no_simulation(monkeypatch)
    monkeypatch.setattr(settings, "AI_MAX_RETRIES", 0)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    service = make_service(handler)
    service.base_url = OPENAI_URL
    try:
        graded = asyncio.run(
            service.grade_short_answer("ما عاصمة مصر؟", "القاهرة عاصمة مصر", "القاهرة عاصمة مصر")
        )
    finally:
        asyncio.run(service.close())

    assert graded["graded_by"] == "lexical"
    assert graded["correct"] is True


def test_short_answer_grading_reports_ai_source(monkeypatch):
    no_simulation(monkeypatch)
    payload = json.dumps({"score": 0.9, "correct": True, "feedback": "ممتاز"}, ensure_ascii=False)
    service = make_service(lambda request: chat_response(payload))
    service.base_url = OPENAI_URL
    try:
        graded = asyncio.run(service.grade_short_answer("السؤال", "نموذج", "إجابة"))
    finally:
        asyncio.run(service.close())

    assert graded["graded_by"] == "ai"
    assert graded["feedback"] == "ممتاز"


def test_retry_classification_is_read_through_the_wrapped_error():
    from fastapi import HTTPException

    retryable = AIServiceError("boom", retryable=True)
    permanent = AIServiceError("nope", retryable=False)

    assert _is_retryable(retryable) is True
    assert _is_retryable(permanent) is False
    # `process_paper` wraps the failure in an HTTPException but keeps the cause.
    try:
        try:
            raise permanent
        except AIServiceError as error:
            raise HTTPException(status_code=500, detail="Processing failed") from error
    except HTTPException as wrapped:
        assert _is_retryable(wrapped) is False


def test_health_endpoint_exposes_the_ai_provider():
    response = client.get("/health")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ai"]["provider"]
    assert body["ai"]["url"].startswith("http")
    assert body["ai"]["simulation_allowed"] in {True, False}
    assert body["ai"]["max_retries"] >= 0


def test_ai_status_matches_the_module_singleton():
    status = global_ai_service.status()
    assert status["url"] == settings.AI_SERVICE_URL.rstrip("/")
    assert status["timeout_seconds"] == settings.AI_SERVICE_TIMEOUT_SECONDS


def register_user(role: str = "teacher") -> dict:
    suffix = uuid.uuid4().hex[:10]
    response = client.post("/api/v1/auth/register", json={
        "username": f"ai_{suffix}",
        "email": f"ai_{suffix}@example.com",
        "password": "secret123",
        "role": role,
    })
    assert response.status_code == 200, response.text
    return {"headers": {"Authorization": f"Bearer {response.json()['access_token']}"}}


def upload_paper(headers: dict, tmp_path) -> int:
    source = tmp_path / "ai_paper.txt"
    source.write_text("ملزمة اختبارية لخدمة الذكاء الاصطناعي", encoding="utf-8")
    with source.open("rb") as handle:
        response = client.post(
            "/api/v1/exam-papers/upload",
            files={"file": ("ai_paper.txt", handle, "text/plain")},
            data={"title": "ai_paper"},
            headers=headers,
        )
    assert response.status_code == 200, response.text
    return response.json()["paper"]["id"]


def test_failed_provider_marks_the_paper_failed_and_stores_no_content(monkeypatch, tmp_path):
    no_simulation(monkeypatch)

    async def always_fails(self, prompt, max_tokens=1000):
        raise AIServiceError("AI provider is unreachable", provider="llama_cpp", retryable=True)

    monkeypatch.setattr(AIService, "_call_ai", always_fails)

    user = register_user()
    paper_id = upload_paper(user["headers"], tmp_path)

    queued = client.post(
        f"/api/v1/exam-papers/{paper_id}/process",
        json={"paper_id": paper_id, "content_types": ["summary", "quiz"]},
        headers=user["headers"],
    )
    assert queued.status_code == 200, queued.text

    deadline = time.time() + 20
    status = "queued"
    while time.time() < deadline and status in {"queued", "processing"}:
        time.sleep(0.3)
        status = client.get(
            f"/api/v1/exam-papers/{paper_id}", headers=user["headers"]
        ).json()["status"]

    assert status == "failed", status

    contents = client.get(
        f"/api/v1/exam-papers/{paper_id}/contents", headers=user["headers"]
    )
    assert contents.status_code == 200, contents.text
    assert contents.json() == []

    logs = client.get(
        f"/api/v1/exam-papers/{paper_id}/logs", headers=user["headers"]
    )
    entries = logs.json()
    assert any(entry["status"] == "failed" for entry in entries)
