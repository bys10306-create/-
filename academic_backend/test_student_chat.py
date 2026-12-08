"""Student chat: AI grade at once, objection, human review. Also guards against self-grading."""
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

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.main import app
from app.models.exam_paper import ContentType, PaperContent
from app.models.notification import Notification
from app.services import handwritten_service as hw

client = TestClient(app)
init_db()

SECRET = "hook-secret"
QUIZ = [
    {"type": "mcq", "question": "عاصمة العراق؟", "options": ["بغداد", "البصرة"], "answer": "بغداد"},
    {"type": "short", "question": "عرّف الفاعل", "answer": "اسم مرفوع", "keywords": ["اسم", "مرفوع"]},
]
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
FILES = [("files", ("p1.png", PNG, "image/png"))]


def _user(role):
    suffix = uuid.uuid4().hex[:10]
    r = client.post("/api/v1/auth/register", json={
        "username": f"u_{suffix}", "email": f"{suffix}@example.com", "password": "secret123", "role": role})
    assert r.status_code == 200, r.text
    d = r.json()
    return {"id": d["user_id"], "headers": {"Authorization": f"Bearer {d['access_token']}"}}


def _paper(owner, with_quiz=True):
    r = client.post("/api/v1/exam-papers/upload", files={"file": ("p.txt", "نص".encode(), "text/plain")},
                    data={"title": "ملزمتي"}, headers=owner["headers"])
    assert r.status_code == 200, r.text
    paper_id = r.json()["paper"]["id"]
    if with_quiz:
        db = SessionLocal()
        db.add(PaperContent(paper_id=paper_id, content_type=ContentType.QUIZ, content_data={"questions": QUIZ}))
        db.commit()
        db.close()
    return paper_id


def _done(job_id, sub_id, q1=1.0, q2=0.5):
    return {
        "job_id": job_id, "external_id": f"hw-{sub_id}", "kind": "grade", "status": "done",
        "result": {
            "transcript": [{"page": 1, "line_no": 1, "question_id": "q1", "words": [
                {"text": "بغداد", "confidence": 0.9, "source": "read"}]}],
            "questions": [
                {"question_id": "q1", "total_score": q1, "max_score": 1, "feedback": "صحيح", "criteria": []},
                {"question_id": "q2", "total_score": q2, "max_score": 2, "feedback": "ناقص", "criteria": []}],
            "total_score": q1 + q2, "max_score": 3, "feedback": "جيد", "requires_review": True,
            "review_reasons": ["كلمات غير مؤكدة"], "segmentation": "model", "stats": {}},
    }


def _webhook(payload):
    body = json.dumps(payload, ensure_ascii=False).encode()
    sig = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    return client.post("/api/v1/grading/webhook", content=body,
                       headers={"X-Signature": f"sha256={sig}", "Content-Type": "application/json"})


@pytest.fixture()
def grader(monkeypatch):
    monkeypatch.setattr(settings, "GRADER_URL", "http://grader.test")
    monkeypatch.setattr(settings, "GRADER_API_KEY", "svc-key")
    monkeypatch.setattr(settings, "GRADER_WEBHOOK_SECRET", SECRET)
    state = {"sent": [], "jobs": {}}

    async def fake_submit(ext_id, questions, images):
        job = uuid.uuid4().hex
        state["sent"].append({"external_id": ext_id, "questions": questions, "job": job})
        return job

    async def fake_fetch(job_id):
        return state["jobs"].get(job_id)

    monkeypatch.setattr(hw, "submit_to_grader", fake_submit)
    monkeypatch.setattr(hw, "fetch_job", fake_fetch)
    return state


def _send(student, paper_id, text="", files=FILES):
    data = {"text": text}
    if paper_id is not None:
        data["paper_id"] = str(paper_id)
    return client.post("/api/v1/chat/messages", data=data, files=files, headers=student["headers"])


def _messages(student):
    return client.get("/api/v1/chat/messages", headers=student["headers"]).json()


def _sent_sheet(grader, student=None):
    student = student or _user("student")
    paper = _paper(student)
    r = _send(student, paper)
    assert r.status_code == 201, r.text
    sub_id = r.json()[0]["submission_id"]
    return student, paper, sub_id, grader["sent"][-1]["job"]


# ---- sending ----

def test_paper_options_list_only_own_papers_with_quiz(grader):
    student = _user("student")
    mine, _ = _paper(student), _paper(student, with_quiz=False)
    _paper(_user("student"))
    options = client.get("/api/v1/chat/papers", headers=student["headers"]).json()
    assert [(o["id"], o["question_count"]) for o in options] == [(mine, 2)]


def test_text_only_gets_help_reply(grader):
    student = _user("student")
    r = _send(student, None, text="مرحبا", files=[])
    assert r.status_code == 201
    assert [m["role"] for m in r.json()] == ["student", "assistant"]
    assert grader["sent"] == []


def test_send_rules(grader, monkeypatch):
    student = _user("student")
    assert _send(_user("teacher"), _paper(student)).status_code == 403   # chat is for students
    assert _send(student, None).status_code == 400                       # paper required with photos
    assert _send(student, _paper(student, with_quiz=False)).status_code == 400
    assert _send(student, _paper(_user("student"))).status_code == 403   # somebody else's paper
    bad = [("files", ("x.pdf", b"%PDF", "application/pdf"))]
    assert _send(student, _paper(student), files=bad).status_code == 400
    assert grader["sent"] == []
    monkeypatch.setattr(settings, "GRADER_URL", "")
    assert _send(student, _paper(student)).status_code == 503


def test_one_sheet_at_a_time(grader):
    student, paper, _, _ = _sent_sheet(grader)
    assert _send(student, paper).status_code == 429
    assert len(grader["sent"]) == 1


# ---- grade shows at once ----

def test_result_appears_in_chat_without_teacher_approval(grader):
    student, paper, sub_id, job = _sent_sheet(grader)
    kinds = [(m["role"], m["kind"]) for m in _messages(student)]
    assert kinds == [("student", "sheet"), ("assistant", "text")]
    assert _webhook(_done(job, sub_id)).json()["applied"] is True
    assert _webhook(_done(job, sub_id)).json()["applied"] is False       # duplicate delivery

    messages = _messages(student)
    result = messages[-1]
    assert (result["role"], result["kind"]) == ("assistant", "result")
    r = result["result"]
    assert (r["total_score"], r["max_score"], r["reviewed_by_human"]) == (1.5, 3, False)
    assert [q["question"] for q in r["questions"]] == ["عاصمة العراق؟", "عرّف الفاعل"]
    assert r["transcript"][0]["words"][0]["text"] == "بغداد"
    assert len(messages) == 3                                            # no duplicate result
    # after_id only returns what is new
    new = client.get(f"/api/v1/chat/messages?after_id={messages[-1]['id']}", headers=student["headers"])
    assert new.json() == []
    assert len(client.get("/api/v1/grading/mine", headers=student["headers"]).json()) == 1


def test_polling_delivers_result_when_webhook_is_missing(grader):
    student, _, sub_id, job = _sent_sheet(grader)
    grader["jobs"][job] = _done(job, sub_id)
    assert _messages(student)[-1]["kind"] == "result"


def test_failed_grading_tells_the_student(grader):
    student, _, sub_id, job = _sent_sheet(grader)
    _webhook({"job_id": job, "external_id": f"hw-{sub_id}", "kind": "grade", "status": "failed", "error": "bad"})
    last = _messages(student)[-1]
    assert last["kind"] == "text" and "تعذّر" in last["content"]
    assert _send(student, _paper(student)).status_code == 201            # free to try again


# ---- objection and human review ----

def test_objection_to_human_resolution(grader):
    student, _, sub_id, job = _sent_sheet(grader)
    _webhook(_done(job, sub_id))
    teacher = _user("teacher")

    assert client.post(f"/api/v1/chat/submissions/{sub_id}/objection", json={"text": "قرأت كلمتي خطأ"},
                       headers=_user("student")["headers"]).status_code == 404   # not their sheet
    r = client.post(f"/api/v1/chat/submissions/{sub_id}/objection", json={"text": "قرأت كلمتي خطأ"},
                    headers=student["headers"])
    assert r.status_code == 200 and r.json()[0]["kind"] == "objection"
    assert client.post(f"/api/v1/chat/submissions/{sub_id}/objection", json={"text": "مرة ثانية"},
                       headers=student["headers"]).status_code == 409

    db = SessionLocal()
    assert db.query(Notification).filter_by(user_id=teacher["id"], type=hw.TYPE_OBJECTION).count() == 1
    db.close()

    # Only reviewers see the queue and can resolve.
    assert client.get("/api/v1/chat/objections", headers=student["headers"]).status_code == 403
    queue = client.get("/api/v1/chat/objections", headers=teacher["headers"]).json()
    mine = next(s for s in queue if s["id"] == sub_id)
    assert mine["objection_text"] == "قرأت كلمتي خطأ" and mine["transcript"]
    body = {"scores": {"q2": 2}, "note": "الإجابة كاملة"}
    assert client.post(f"/api/v1/chat/objections/{sub_id}/resolve", json=body,
                       headers=student["headers"]).status_code == 403
    assert client.post(f"/api/v1/chat/objections/{sub_id}/resolve", json={"scores": {"q2": 9}},
                       headers=teacher["headers"]).status_code == 400
    done = client.post(f"/api/v1/chat/objections/{sub_id}/resolve", json=body, headers=teacher["headers"])
    assert done.status_code == 200
    assert done.json()["total_score"] == 3 and done.json()["objection_status"] == "resolved"
    assert sub_id not in [s["id"] for s in client.get("/api/v1/chat/objections", headers=teacher["headers"]).json()]
    assert client.post(f"/api/v1/chat/objections/{sub_id}/resolve", json=body,
                       headers=teacher["headers"]).status_code == 409

    final = _messages(student)[-1]
    assert (final["role"], final["kind"]) == ("reviewer", "resolved")
    assert "3 من 3" in final["content"] and "الإجابة كاملة" in final["content"]
    # The result card now shows the human-corrected grade.
    result = next(m for m in _messages(student) if m["kind"] == "result")["result"]
    assert result["total_score"] == 3 and result["reviewed_by_human"] is True


def test_reviewer_can_confirm_the_ai_grade(grader):
    student, _, sub_id, job = _sent_sheet(grader)
    _webhook(_done(job, sub_id))
    client.post(f"/api/v1/chat/submissions/{sub_id}/objection", json={"text": "أرى الدرجة قليلة"},
                headers=student["headers"])
    teacher = _user("teacher")
    client.post(f"/api/v1/chat/objections/{sub_id}/resolve", json={}, headers=teacher["headers"])
    assert "أكّد الدرجة" in _messages(student)[-1]["content"]


def test_cannot_object_before_grading(grader):
    student, _, sub_id, _ = _sent_sheet(grader)
    r = client.post(f"/api/v1/chat/submissions/{sub_id}/objection", json={"text": "اعتراض مبكر"},
                    headers=student["headers"])
    assert r.status_code == 409


# ---- security ----

def test_student_cannot_grade_their_own_chat_sheet(grader):
    """The student owns the paper behind the sheet, so the teacher-review route must refuse them."""
    student, _, sub_id, job = _sent_sheet(grader)
    _webhook(_done(job, sub_id))
    r = client.post(f"/api/v1/grading/submissions/{sub_id}/review",
                    json={"scores": {"q1": 1, "q2": 2}, "approve": True}, headers=student["headers"])
    assert r.status_code == 403
    result = next(m for m in _messages(student) if m["kind"] == "result")["result"]
    assert result["total_score"] == 1.5


def test_cannot_delete_sheet_while_objection_is_open(grader):
    student, _, sub_id, job = _sent_sheet(grader)
    _webhook(_done(job, sub_id))
    client.post(f"/api/v1/chat/submissions/{sub_id}/objection", json={"text": "اعتراض"}, headers=student["headers"])
    assert client.delete(f"/api/v1/grading/submissions/{sub_id}", headers=student["headers"]).status_code == 409
