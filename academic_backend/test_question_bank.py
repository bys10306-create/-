import csv
import io
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mktemp(suffix='.db')}"

from fastapi.testclient import TestClient
from app.main import app
from app.core.database import init_db, SessionLocal

client = TestClient(app)
init_db()


def register(role: str) -> dict:
    suffix = uuid.uuid4().hex[:8]
    resp = client.post("/api/v1/auth/register", json={
        "username": f"{role}_{suffix}",
        "email": f"{role}_{suffix}@test.com",
        "password": "secret123",
        "full_name": f"{role} تجريبي",
        "role": role,
    })
    assert resp.status_code == 200, resp.text
    return {"headers": {"Authorization": f"Bearer {resp.json()['access_token']}"}}


def create_admin() -> dict:
    from app.core.security import hash_password
    from app.models.user import User

    suffix = uuid.uuid4().hex[:8]
    session = SessionLocal()
    try:
        admin = User(
            username=f"admin_{suffix}",
            email=f"admin_{suffix}@example.com",
            password_hash=hash_password("secret123"),
            full_name="مدير بنك الأسئلة",
            role="admin",
        )
        session.add(admin)
        session.commit()
    finally:
        session.close()
    token = client.post("/api/v1/auth/login", data={
        "username": f"admin_{suffix}",
        "password": "secret123",
    }).json()["access_token"]
    return {"headers": {"Authorization": f"Bearer {token}"}}


def create_question(headers: dict, **overrides) -> dict:
    payload = {
        "subject": "رياضيات",
        "grade_level": "السادس الإعدادي",
        "branch": "علمي",
        "chapter": "الفصل الأول",
        "topic": "المشتقات",
        "source": "ministry",
        "year": 2024,
        "difficulty": "medium",
        "question_type": "mcq",
        "question_text": "ما هو مشتق الدالة x^2؟",
        "options": ["x", "2x", "x^2", "2"],
        "correct_answer": 1,
        "explanation": "مشتق x^2 هو 2x.",
    }
    payload.update(overrides)
    resp = client.post("/api/v1/question-bank/questions", json=payload, headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_question_bank_workflow():
    teacher = register("teacher")
    student = register("student")
    admin = create_admin()

    # --- Auth / roles ---
    resp = client.post("/api/v1/question-bank/questions", json={"subject": "x", "question_text": "?", "correct_answer": 0})
    assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"
    print("[OK] Unauthenticated create rejected (401)")

    resp = client.post("/api/v1/question-bank/questions", json={
        "subject": "x", "question_text": "?", "correct_answer": 0,
    }, headers=student["headers"])
    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}"
    print("[OK] Student create rejected (403)")

    # --- Create (pending) ---
    mcq = create_question(teacher["headers"])
    assert mcq["status"] == "pending"
    mcq_id = mcq["id"]
    print(f"[OK] Teacher created pending MCQ id={mcq_id}")

    # Invalid payloads are rejected with 422
    resp = client.post("/api/v1/question-bank/questions", json={
        "subject": "رياضيات", "question_type": "mcq", "question_text": "بلا خيارات", "correct_answer": 0,
    }, headers=teacher["headers"])
    assert resp.status_code == 422, resp.text
    resp = client.post("/api/v1/question-bank/questions", json={
        "subject": "رياضيات", "question_type": "mcq", "question_text": "خيار خاطئ",
        "options": ["أ", "ب"], "correct_answer": 5,
    }, headers=teacher["headers"])
    assert resp.status_code == 422, resp.text
    print("[OK] Invalid questions rejected (422)")

    # --- Training only sees approved questions ---
    resp = client.get("/api/v1/question-bank/train", headers=student["headers"])
    assert resp.status_code == 404, f"Expected 404 before approval, got {resp.status_code}"
    print("[OK] Training returns 404 while nothing is approved")

    # --- Review rules ---
    resp = client.post(f"/api/v1/question-bank/questions/{mcq_id}/approve", json={}, headers=teacher["headers"])
    assert resp.status_code == 403, f"Author approved their own question: {resp.status_code}"
    print("[OK] Author cannot approve own question (403)")

    resp = client.post(f"/api/v1/question-bank/questions/{mcq_id}/approve", json={"note": "مراجعة"},
                       headers=admin["headers"])
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "approved"
    print("[OK] Admin approved the question")

    # --- Training hides the answer ---
    resp = client.get("/api/v1/question-bank/train?subject=رياضيات", headers=student["headers"])
    assert resp.status_code == 200, resp.text
    served = resp.json()
    assert served["id"] == mcq_id
    assert "correct_answer" not in served and "explanation" not in served
    print("[OK] Training question hides answer and explanation")

    # --- Auto grading: correct by index ---
    resp = client.post(f"/api/v1/question-bank/train/{mcq_id}/answer", json={"answer": 1},
                       headers=student["headers"])
    assert resp.status_code == 200, resp.text
    result = resp.json()
    assert result["is_correct"] is True and result["graded_by"] == "auto"
    assert result["explanation"] == "مشتق x^2 هو 2x."
    print("[OK] MCQ graded correct by index")

    # --- Auto grading: wrong, option text accepted ---
    resp = client.post(f"/api/v1/question-bank/train/{mcq_id}/answer", json={"answer": "x"},
                       headers=student["headers"])
    assert resp.status_code == 200
    result = resp.json()
    assert result["is_correct"] is False
    assert "2x" in (result["feedback"] or "")
    print("[OK] Wrong MCQ graded with the correct option in feedback")

    # --- True/False ---
    tf = create_question(teacher["headers"], question_type="true_false", question_text="الأرض كروية؟",
                         options=None, correct_answer=True, chapter="الجغرافيا", topic=None, subject="جغرافيا")
    client.post(f"/api/v1/question-bank/questions/{tf['id']}/approve", json={}, headers=admin["headers"])
    resp = client.post(f"/api/v1/question-bank/train/{tf['id']}/answer", json={"answer": "صح"},
                       headers=student["headers"])
    assert resp.json()["is_correct"] is True
    print("[OK] True/False graded from Arabic text")

    # --- Short answer: lexical grading with Arabic normalization ---
    sa = create_question(teacher["headers"], question_type="short_answer", question_text="ما وحدة قياس القوة؟",
                         options=None, correct_answer="النيوتن", chapter="الفيزياء", topic="الوحدات", subject="فيزياء")
    client.post(f"/api/v1/question-bank/questions/{sa['id']}/approve", json={}, headers=admin["headers"])
    resp = client.post(f"/api/v1/question-bank/train/{sa['id']}/answer", json={"answer": "النيوتن"},
                       headers=student["headers"])
    result = resp.json()
    assert result["is_correct"] is True and result["graded_by"] == "lexical"
    resp = client.post(f"/api/v1/question-bank/train/{sa['id']}/answer", json={"answer": "الجول"},
                       headers=student["headers"])
    assert resp.json()["is_correct"] is False
    print("[OK] Short answer graded lexically")

    # --- Student stats ---
    resp = client.get("/api/v1/question-bank/me/stats", headers=student["headers"])
    assert resp.status_code == 200, resp.text
    stats = resp.json()
    assert stats["attempts"] == 5, stats
    assert stats["correct"] == 3, stats
    assert any(topic["attempts"] == 2 for topic in stats["weak_topics"])
    print(f"[OK] Stats computed: {stats['correct']}/{stats['attempts']} = {stats['accuracy']}")

    # --- Browsing is staff-only ---
    resp = client.get("/api/v1/question-bank/questions", headers=student["headers"])
    assert resp.status_code == 403
    resp = client.get("/api/v1/question-bank/questions?subject=رياضيات", headers=teacher["headers"])
    assert resp.status_code == 200 and all(q["subject"] == "رياضيات" for q in resp.json())
    print("[OK] Browse restricted to staff and filtered by subject")

    # --- Subjects summary ---
    resp = client.get("/api/v1/question-bank/subjects", headers=student["headers"])
    subjects = {item["subject"]: item for item in resp.json()}
    assert subjects["رياضيات"]["approved"] == 1
    assert subjects["رياضيات"]["pending"] == 0  # pending hidden from students
    print("[OK] Subjects summary counts approved questions")

    # --- CSV import ---
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["subject", "chapter", "question_text", "options", "correct_answer",
                     "question_type", "difficulty", "year", "explanation"])
    writer.writerow(["كيمياء", "الأول", "عدد إلكترونات الهيدروجين؟", '["0", "1", "2"]', "1",
                     "mcq", "easy", "2023", "ذرة الهيدروجين فيها إلكترون واحد."])
    writer.writerow(["كيمياء", "", "سؤال بلا نص خيارات", "", "0", "mcq", "easy", "", ""])
    resp = client.post(
        "/api/v1/question-bank/questions/import",
        files={"file": ("bank.csv", buffer.getvalue().encode("utf-8-sig"), "text/csv")},
        headers=teacher["headers"],
    )
    assert resp.status_code == 200, resp.text
    imported = resp.json()
    assert imported["created"] == 1, imported
    assert imported["skipped"] == 1 and imported["errors"][0]["row"] == 3, imported
    print("[OK] CSV import created 1 row and reported 1 bad row")

    # Imported questions stay pending until reviewed
    resp = client.get("/api/v1/question-bank/questions?subject=كيمياء&status=pending", headers=teacher["headers"])
    assert len(resp.json()) == 1
    print("[OK] Imported questions start as pending")

    # --- Edit / delete ---
    chem_id = resp.json()[0]["id"]
    resp = client.patch(f"/api/v1/question-bank/questions/{chem_id}", json={"difficulty": "hard"},
                        headers=teacher["headers"])
    assert resp.status_code == 200 and resp.json()["difficulty"] == "hard"
    resp = client.delete(f"/api/v1/question-bank/questions/{chem_id}", headers=student["headers"])
    assert resp.status_code == 403
    resp = client.delete(f"/api/v1/question-bank/questions/{chem_id}", headers=teacher["headers"])
    assert resp.status_code == 200
    print("[OK] Edit and delete respect ownership")


def test_mock_exam_workflow():
    from datetime import datetime, timedelta, timezone

    from app.core.database import SessionLocal
    from app.models.question_bank import PracticeExam

    teacher = register("teacher")
    student = register("student")
    other = register("student")
    admin = create_admin()

    # Three approved questions in a dedicated subject.
    created: dict = {}
    for index in range(3):
        question = create_question(
            teacher["headers"],
            subject="اختبار_المحاكي",
            chapter=f"فصل {index + 1}",
            question_text=f"سؤال المحاكي رقم {index + 1}",
            options=["أ", "ب", "ج", "د"],
            correct_answer=index % 4,
        )
        client.post(f"/api/v1/question-bank/questions/{question['id']}/approve", json={}, headers=admin["headers"])
        created[question["id"]] = index % 4

    # Start a 2-question, 30-minute exam.
    resp = client.post("/api/v1/question-bank/mock-exams", json={
        "subject": "اختبار_المحاكي", "question_count": 2, "duration_minutes": 30,
    }, headers=student["headers"])
    assert resp.status_code == 200, resp.text
    exam = resp.json()
    exam_id = exam["id"]
    assert exam["status"] == "in_progress"
    assert len(exam["questions"]) == 2
    assert exam["seconds_left"] > 0
    assert all("correct_answer" not in question for question in exam["questions"])
    print(f"[OK] Started mock exam id={exam_id} with {len(exam['questions'])} questions")

    # Someone else cannot read it.
    resp = client.get(f"/api/v1/question-bank/mock-exams/{exam_id}", headers=other["headers"])
    assert resp.status_code == 403, resp.text
    print("[OK] Mock exam is private to its owner (403)")

    # Answer the first correctly and the second wrongly.
    first, second = exam["questions"][0], exam["questions"][1]
    answers = [
        {"question_id": first["id"], "answer": created[first["id"]]},
        {"question_id": second["id"], "answer": (created[second["id"]] + 1) % 4},
    ]
    resp = client.post(f"/api/v1/question-bank/mock-exams/{exam_id}/submit", json={"answers": answers},
                       headers=student["headers"])
    assert resp.status_code == 200, resp.text
    report = resp.json()
    assert report["score"] == 1 and report["total"] == 2 and report["percentage"] == 50.0, report
    assert report["status"] == "submitted"
    assert all(item["correct_answer"] is not None for item in report["items"])
    print("[OK] Submitted exam graded 1/2 with full review data")

    # Cannot submit twice.
    resp = client.post(f"/api/v1/question-bank/mock-exams/{exam_id}/submit", json={"answers": []},
                       headers=student["headers"])
    assert resp.status_code == 409
    print("[OK] Double submission rejected (409)")

    # The stored report is retrievable.
    resp = client.get(f"/api/v1/question-bank/mock-exams/{exam_id}/report", headers=student["headers"])
    assert resp.status_code == 200 and resp.json()["score"] == 1
    print("[OK] Stored report retrieved")

    # History list.
    resp = client.get("/api/v1/question-bank/mock-exams", headers=student["headers"])
    assert resp.status_code == 200
    assert any(item["id"] == exam_id for item in resp.json())
    print("[OK] Exam appears in the student's history")

    # Expired exams still accept the final submission but are marked expired.
    resp = client.post("/api/v1/question-bank/mock-exams", json={
        "subject": "اختبار_المحاكي", "question_count": 1, "duration_minutes": 1,
    }, headers=student["headers"])
    late_id = resp.json()["id"]
    session = SessionLocal()
    try:
        row = session.query(PracticeExam).filter(PracticeExam.id == late_id).first()
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        session.commit()
    finally:
        session.close()
    resp = client.post(f"/api/v1/question-bank/mock-exams/{late_id}/submit", json={"answers": []},
                       headers=student["headers"])
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "expired", resp.json()
    print("[OK] Late submission is graded and marked expired")

    # Attempts feed the student's stats as well.
    resp = client.get("/api/v1/question-bank/me/stats", headers=student["headers"])
    assert resp.json()["attempts"] >= 2
    print("[OK] Mock exam answers count towards student stats")


if __name__ == "__main__":
    test_question_bank_workflow()
    test_mock_exam_workflow()
    print("\nAll question bank tests passed.")
