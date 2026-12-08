"""Integration with grader_service: client, signed webhook, polling, review, student view."""
import hashlib
import hmac
import json
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mktemp(suffix='.db')}")
os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-that-is-long-enough-for-tests-123456")

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.main import app
from app.models.exam_paper import ContentType, PaperContent
from app.models.handwritten import HandwrittenSubmission
from app.models.notification import Notification
from app.services import handwritten_service as hw

client = TestClient(app)
init_db()

SECRET = "hook-secret"
QUIZ = [
    {"type": "mcq", "question": "عاصمة العراق؟", "options": ["بغداد", "البصرة"], "answer": "بغداد"},
    {"type": "true_false", "question": "الماء يغلي عند 100 درجة", "answer": True},
    {"type": "short", "question": "عرّف الفاعل", "answer": "اسم مرفوع", "keywords": ["اسم", "مرفوع"]},
]
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def _user(role):
    suffix = uuid.uuid4().hex[:10]
    r = client.post("/api/v1/auth/register", json={
        "username": f"u_{suffix}", "email": f"{suffix}@example.com", "password": "secret123", "role": role})
    assert r.status_code == 200, r.text
    d = r.json()
    return {"id": d["user_id"], "username": f"u_{suffix}",
            "headers": {"Authorization": f"Bearer {d['access_token']}"}}


def _paper(owner, with_quiz=True):
    r = client.post("/api/v1/exam-papers/upload", files={"file": ("p.txt", "نص".encode(), "text/plain")},
                    data={"title": "ملزمة القواعد"}, headers=owner["headers"])
    assert r.status_code == 200, r.text
    paper_id = r.json()["paper"]["id"]
    if with_quiz:
        db = SessionLocal()
        db.add(PaperContent(paper_id=paper_id, content_type=ContentType.QUIZ, content_data={"questions": QUIZ}))
        db.commit()
        db.close()
    return paper_id


def _result(job_id, sub_id, requires_review=True):
    return {
        "job_id": job_id, "external_id": f"hw-{sub_id}", "kind": "grade", "status": "done",
        "result": {
            "transcript": [{"page": 1, "line_no": 1, "question_id": "q1", "words": [
                {"text": "بغداد", "confidence": 0.95, "source": "read"},
                {"text": "العاصمة", "confidence": 0.6, "source": "inferred", "original_read": "العاصمه",
                 "inference_reason": "سياق"}]}],
            "questions": [
                {"question_id": "q1", "total_score": 1, "max_score": 1, "feedback": "صحيح", "criteria": []},
                {"question_id": "q2", "total_score": 0, "max_score": 1, "feedback": "", "criteria": []},
                {"question_id": "q3", "total_score": 1.5, "max_score": 2, "feedback": "جيد", "criteria": []}],
            "total_score": 2.5, "max_score": 4, "feedback": "جيد",
            "requires_review": requires_review, "review_reasons": ["كلمات غير مؤكدة"] if requires_review else [],
            "segmentation": "model", "stats": {"total_words": 2}},
    }


@pytest.fixture()
def grader(monkeypatch):
    monkeypatch.setattr(settings, "GRADER_URL", "http://grader.test")
    monkeypatch.setattr(settings, "GRADER_API_KEY", "svc-key")
    monkeypatch.setattr(settings, "GRADER_WEBHOOK_SECRET", SECRET)
    monkeypatch.setattr(settings, "GRADER_CALLBACK_URL", "http://localhost:8000/api/v1/grading/webhook")
    state = {"sent": [], "jobs": {}}

    async def fake_submit(ext_id, questions, images):
        job = uuid.uuid4().hex
        state["sent"].append({"external_id": ext_id, "questions": questions, "images": images, "job": job})
        return job

    async def fake_fetch(job_id):
        return state["jobs"].get(job_id)

    monkeypatch.setattr(hw, "submit_to_grader", fake_submit)
    monkeypatch.setattr(hw, "fetch_job", fake_fetch)
    return state


def _submit(teacher, paper_id, student=None, name="أحمد", files=None):
    data = {"student_name": name}
    if student:
        data["student_username"] = student["username"]
    return client.post(f"/api/v1/grading/papers/{paper_id}/submissions", data=data,
                       files=files or [("files", ("p1.png", PNG, "image/png"))], headers=teacher["headers"])


def _webhook(payload, secret=SECRET):
    body = json.dumps(payload, ensure_ascii=False).encode()
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post("/api/v1/grading/webhook", content=body,
                       headers={"X-Signature": f"sha256={sig}", "Content-Type": "application/json"})


# ---- quiz -> grader questions ----

def test_build_questions_maps_quiz_types():
    qs = hw.build_questions(QUIZ)
    assert [q["id"] for q in qs] == ["q1", "q2", "q3"]
    assert "بغداد | البصرة" in qs[0]["text"] and qs[0]["model_answer"] == "بغداد"
    assert qs[1]["model_answer"] == "صح"
    assert qs[2]["rubric"][0]["max_points"] == 2 and "مرفوع" in qs[2]["rubric"][0]["description"]


# ---- HTTP client against the real grader contract ----

@pytest.mark.asyncio
async def test_client_sends_multipart_with_api_key(monkeypatch):
    monkeypatch.setattr(settings, "GRADER_URL", "http://grader.test/")
    monkeypatch.setattr(settings, "GRADER_API_KEY", "svc-key")
    monkeypatch.setattr(settings, "GRADER_CALLBACK_URL", "http://platform/cb")
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["key"] = request.headers.get("x-api-key")
        seen["body"] = request.content.decode("utf-8", "replace")
        return httpx.Response(202, json={"job_id": "abc", "status": "queued"})

    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    job = await hw.submit_to_grader("hw-1", hw.build_questions(QUIZ), [("a.png", PNG, "image/png")])
    assert job == "abc"
    assert seen["url"] == "http://grader.test/grade" and seen["key"] == "svc-key"
    assert 'name="payload"' in seen["body"] and '"callback_url": "http://platform/cb"' in seen["body"]
    assert 'name="files"; filename="a.png"' in seen["body"]


@pytest.mark.asyncio
async def test_client_raises_on_refusal(monkeypatch):
    monkeypatch.setattr(settings, "GRADER_URL", "http://grader.test")
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(
        transport=httpx.MockTransport(lambda r: httpx.Response(401, json={})), **kw))
    with pytest.raises(hw.GraderError):
        await hw.submit_to_grader("hw-1", [], [("a.png", PNG, "image/png")])


# ---- upload ----

def test_feature_disabled_without_grader_url(monkeypatch):
    monkeypatch.setattr(settings, "GRADER_URL", "")
    teacher = _user("teacher")
    assert _submit(teacher, _paper(teacher)).status_code == 503


def test_upload_rules(grader):
    teacher, student = _user("teacher"), _user("student")
    assert _submit(student, _paper(student)).status_code == 403  # students cannot upload sheets
    assert _submit(teacher, _paper(teacher, with_quiz=False)).status_code == 400
    paper = _paper(teacher)
    assert _submit(_user("teacher"), paper).status_code == 403  # not the paper's owner
    bad = [("files", ("x.pdf", b"%PDF", "application/pdf"))]
    assert _submit(teacher, paper, files=bad).status_code == 400
    assert _submit(teacher, paper, name="").status_code == 400
    assert grader["sent"] == []


def test_grader_down_leaves_no_row(monkeypatch, grader):
    async def down(*a):
        raise hw.GraderError("تعذّر الاتصال بخدمة التصحيح")

    monkeypatch.setattr(hw, "submit_to_grader", down)
    teacher = _user("teacher")
    paper = _paper(teacher)
    assert _submit(teacher, paper).status_code == 502
    db = SessionLocal()
    assert db.query(HandwrittenSubmission).filter_by(paper_id=paper).count() == 0
    db.close()


# ---- webhook ----

def test_webhook_flow_review_and_student_view(grader):
    teacher, student = _user("teacher"), _user("student")
    paper = _paper(teacher)
    r = _submit(teacher, paper, student=student)
    assert r.status_code == 202, r.text
    sub = r.json()
    assert sub["status"] == "queued" and sub["student_id"] == student["id"]
    sent = grader["sent"][0]
    assert sent["external_id"] == f"hw-{sub['id']}" and len(sent["questions"]) == 3

    # Wrong signature is refused and changes nothing.
    assert _webhook(_result(sent["job"], sub["id"]), secret="wrong").status_code == 401
    ok = _webhook(_result(sent["job"], sub["id"]))
    assert ok.status_code == 200 and ok.json()["applied"] is True
    # Delivered twice (grader retries): stored once.
    assert _webhook(_result(sent["job"], sub["id"])).json()["applied"] is False

    got = client.get(f"/api/v1/grading/submissions/{sub['id']}", headers=teacher["headers"]).json()
    assert got["status"] == "graded" and got["total_score"] == 2.5 and got["requires_review"] is True
    assert got["transcript"][0]["words"][1]["source"] == "inferred"
    # Needs review: hidden from the student until approved.
    assert client.get("/api/v1/grading/mine", headers=student["headers"]).json() == []
    # The student cannot open the teacher's view either.
    assert client.get(f"/api/v1/grading/submissions/{sub['id']}", headers=student["headers"]).status_code == 403

    bad = client.post(f"/api/v1/grading/submissions/{sub['id']}/review",
                      json={"scores": {"q2": 5}}, headers=teacher["headers"])
    assert bad.status_code == 400
    reviewed = client.post(f"/api/v1/grading/submissions/{sub['id']}/review",
                           json={"scores": {"q2": 1}, "note": "راجعت", "approve": True},
                           headers=teacher["headers"]).json()
    assert reviewed["status"] == "approved" and reviewed["total_score"] == 3.5 and reviewed["is_published"]

    mine = client.get("/api/v1/grading/mine", headers=student["headers"]).json()
    assert len(mine) == 1 and mine[0]["total_score"] == 3.5 and mine[0]["teacher_note"] == "راجعت"
    assert [q["score"] for q in mine[0]["questions"]] == [1, 1, 1.5]
    db = SessionLocal()
    assert db.query(Notification).filter_by(user_id=student["id"], type=hw.TYPE_HANDWRITTEN_GRADED).count() == 1
    db.close()


def test_webhook_for_unknown_submission_is_ignored(grader):
    assert _webhook(_result("nope", 999999)).json()["applied"] is False


def test_webhook_refused_when_secret_not_configured(grader, monkeypatch):
    monkeypatch.setattr(settings, "GRADER_WEBHOOK_SECRET", "")
    assert _webhook(_result("x", 1), secret="").status_code == 401


# ---- polling fallback ----

def test_polling_picks_up_result_and_failure(grader):
    teacher = _user("teacher")
    paper = _paper(teacher)
    a = _submit(teacher, paper, name="سارة").json()
    b = _submit(teacher, paper, name="علي").json()
    ja, jb = grader["sent"][0]["job"], grader["sent"][1]["job"]
    grader["jobs"][ja] = _result(ja, a["id"], requires_review=False)
    grader["jobs"][jb] = {"job_id": jb, "status": "failed", "error": "model returned invalid JSON"}

    subs = client.get(f"/api/v1/grading/papers/{paper}/submissions", headers=teacher["headers"]).json()
    by_id = {s["id"]: s for s in subs}
    assert by_id[a["id"]]["status"] == "graded" and by_id[a["id"]]["is_published"] is True
    assert by_id[b["id"]]["status"] == "failed" and "invalid JSON" in by_id[b["id"]]["error"]
    # Failed sheets are listed before finished ones that need nothing.
    assert [s["id"] for s in subs] == [b["id"], a["id"]]


def test_review_refused_before_grading(grader):
    teacher = _user("teacher")
    sub = _submit(teacher, _paper(teacher)).json()
    r = client.post(f"/api/v1/grading/submissions/{sub['id']}/review", json={"approve": True},
                    headers=teacher["headers"])
    assert r.status_code == 409


def test_deleting_paper_removes_its_sheets(grader):
    teacher = _user("teacher")
    paper = _paper(teacher)
    sub = _submit(teacher, paper).json()
    assert client.delete(f"/api/v1/exam-papers/{paper}", headers=teacher["headers"]).status_code == 200
    db = SessionLocal()
    assert db.query(HandwrittenSubmission).filter_by(id=sub["id"]).first() is None
    db.close()
