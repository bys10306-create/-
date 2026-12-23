import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import config, llm


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(config, "API_KEY", "k")
    from app.main import app
    with TestClient(app) as c:
        yield c


def fake_ask(content, max_tokens=4000, system=None):
    text = content[-1]["text"] if isinstance(content, list) else content
    if "نظام قراءة خط يد" in text:
        return json.dumps({"lines": [{"page": 1, "line_no": 1, "words": [
            {"text": "الفتوحات", "confidence": 0.95},
            {"text": "الاسلامية", "confidence": 0.4, "alternatives": ["الاقتصادية"]},
            {"text": "بدأت", "confidence": 0.9}]}]}, ensure_ascii=False)
    if "كلمات غير واضحة" in text:
        return json.dumps({"resolutions": [{"index": 1, "chosen": "الإسلامية",
                           "confidence": 0.85, "reason": "سياق تاريخي"}]}, ensure_ascii=False)
    return json.dumps({"criteria": [
        {"id": "c1", "score": 9, "justification": "ok", "evidence": "x", "depends_on_uncertain": True}],
        "feedback": "جيد"}, ensure_ascii=False)


def png():
    b = io.BytesIO()
    Image.new("RGB", (50, 50), "white").save(b, "PNG")
    return b.getvalue()


def test_full_flow(client, monkeypatch):
    monkeypatch.setattr(llm, "ask", fake_ask)
    payload = {"external_id": "s1", "question": "q",
               "rubric": [{"id": "c1", "description": "d", "max_points": 5}]}
    r = client.post("/grade", headers={"X-API-Key": "k"},
                    data={"payload": json.dumps(payload)},
                    files=[("files", ("a.png", png(), "image/png"))])
    assert r.status_code == 202
    j = client.get(f"/grade/{r.json()['job_id']}", headers={"X-API-Key": "k"}).json()
    assert j["status"] == "done"
    res = j["result"]
    assert res["total_score"] == 5            # قُصّت من 9 إلى الحد الأعلى
    assert res["requires_review"] is True      # تعتمد على كلمة مستنتجة
    srcs = [w["source"] for w in res["transcript"][0]["words"]]
    assert srcs == ["read", "inferred", "read"]


def test_auth(client):
    assert client.get("/grade/x", headers={"X-API-Key": "bad"}).status_code == 401


# ---- v0.2: عدة أسئلة، إعادة التصحيح، أمان الويب هوك ----

MULTI = {"external_id": "s2", "subject": "physics", "questions": [
    {"id": "q1", "text": "q", "expected_answer": "5", "answer_tolerance": 0,
     "rubric": [{"id": "c1", "description": "d", "max_points": 5}]}]}


def test_multi_question_payload_via_api(client, monkeypatch):
    monkeypatch.setattr(llm, "ask", fake_ask)
    r = client.post("/grade", headers={"X-API-Key": "k"},
                    data={"payload": json.dumps(MULTI)},
                    files=[("files", ("a.png", png(), "image/png"))])
    assert r.status_code == 202
    res = client.get(f"/grade/{r.json()['job_id']}", headers={"X-API-Key": "k"}).json()["result"]
    assert res["kind"] == "grade"
    q = res["questions"][0]
    assert q["question_id"] == "q1" and q["requires_review"] is True
    assert any("سؤال علمي" in x for x in q["review_reasons"])


def test_invalid_payload_returns_422_not_500(client):
    r = client.post("/grade", headers={"X-API-Key": "k"},
                    data={"payload": json.dumps({"external_id": "x", "question": "q"})},
                    files=[("files", ("a.png", png(), "image/png"))])
    assert r.status_code == 422


def test_callback_refused_without_webhook_secret(client, monkeypatch):
    monkeypatch.setattr(config, "WEBHOOK_SECRET", "")
    monkeypatch.setattr(config, "ALLOWED_CALLBACK_HOSTS", ["localhost"])
    payload = {**MULTI, "callback_url": "http://localhost/cb"}
    r = client.post("/grade", headers={"X-API-Key": "k"},
                    data={"payload": json.dumps(payload)},
                    files=[("files", ("a.png", png(), "image/png"))])
    assert r.status_code == 500


def test_regrade_endpoint_signs_webhook(client, monkeypatch):
    import hashlib
    import hmac

    from app import main

    monkeypatch.setattr(llm, "ask", fake_ask)
    monkeypatch.setattr(config, "WEBHOOK_SECRET", "s3cret")
    monkeypatch.setattr(config, "ALLOWED_CALLBACK_HOSTS", ["localhost"])
    sent = []

    class Resp:
        status_code = 200

    monkeypatch.setattr(main.httpx, "post",
                        lambda url, content, headers, timeout: sent.append((content, headers)) or Resp())
    body = {"external_id": "s3", "callback_url": "http://localhost/cb",
            "question": MULTI["questions"][0],
            "lines": [{"page": 1, "line_no": 1, "words": [
                {"text": "5", "confidence": 0.99, "source": "read"}]}]}
    r = client.post("/regrade", headers={"X-API-Key": "k"}, json=body)
    assert r.status_code == 202
    assert len(sent) == 1
    raw, headers = sent[0]
    expected = hmac.new(b"s3cret", raw, hashlib.sha256).hexdigest()
    assert headers["X-Signature"] == f"sha256={expected}"
    payload = json.loads(raw)
    assert payload["kind"] == "regrade" and payload["status"] == "done"
    assert payload["result"]["question_id"] == "q1"


def test_regrade_requires_key(client):
    assert client.post("/regrade", json={}).status_code == 401


def test_rate_limit_blocks_after_quota(client, monkeypatch):
    from app import main as main_module

    monkeypatch.setattr(config, "RATE_LIMIT_PER_MINUTE", 2)
    main_module._rate_hits.clear()

    first = client.get("/grade/x", headers={"X-API-Key": "k"})
    second = client.get("/grade/x", headers={"X-API-Key": "k"})
    assert first.status_code != 429 and second.status_code != 429

    blocked = client.get("/grade/x", headers={"X-API-Key": "k"})
    assert blocked.status_code == 429
    assert blocked.headers.get("Retry-After")

    # فحص الصحة لا يُحجب حتى بعد تجاوز الحد.
    assert client.get("/health").status_code == 200


def test_jobs_listing_requires_key(client):
    assert client.get("/jobs").status_code == 401
    response = client.get("/jobs", headers={"X-API-Key": "k"})
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_review_endpoint_saves_teacher_score(client, monkeypatch):
    monkeypatch.setattr(llm, "ask", fake_ask)
    payload = {"external_id": "rev1", "question": "q",
               "rubric": [{"id": "c1", "description": "d", "max_points": 5}]}
    response = client.post("/grade", headers={"X-API-Key": "k"},
                           data={"payload": json.dumps(payload)},
                           files=[("files", ("a.png", png(), "image/png"))])
    job_id = response.json()["job_id"]
    assert client.get(f"/grade/{job_id}", headers={"X-API-Key": "k"}).json()["status"] == "done"

    # بلا مفتاح: مرفوض.
    assert client.post(f"/grade/{job_id}/review",
                       json={"criterion_id": "c1", "score": 3}).status_code == 401
    # معيار غير موجود.
    response = client.post(f"/grade/{job_id}/review", headers={"X-API-Key": "k"},
                           json={"criterion_id": "zzz", "score": 1})
    assert response.status_code == 404
    # درجة خارج الحد الأعلى.
    response = client.post(f"/grade/{job_id}/review", headers={"X-API-Key": "k"},
                           json={"criterion_id": "c1", "score": 9})
    assert response.status_code == 422
    # مراجعة صحيحة.
    response = client.post(f"/grade/{job_id}/review", headers={"X-API-Key": "k"},
                           json={"criterion_id": "c1", "score": 3.5, "note": "مراجعة"})
    assert response.status_code == 200
    assert response.json()["reviews"][0]["score"] == 3.5
    # تظهر عند جلب حالة المهمة.
    status = client.get(f"/grade/{job_id}", headers={"X-API-Key": "k"}).json()
    assert status["reviews"][0]["note"] == "مراجعة"
