import sys
import os
import tempfile
import asyncio
import pathlib
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Use a temp DB so we don't pollute the real one
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mktemp(suffix='.db')}"

from fastapi.testclient import TestClient
from app.main import app
from app.core.database import init_db

client = TestClient(app)
init_db()


def create_sample_txt(path: str):
    content = """ملزمة الرياضيات - الفصل الأول
الجبر هو فرع من الرياضيات يدرس العلاقات والعمليات.
الدوال: الاقتران هو علاقة تربط كل عنصر من المجال بعنصر واحد فقط في المدى.
المعادلات الخطية: معادلة من الدرجة الأولى تمثل خطاً مستقيماً.
المتغيرات: رموز تمثل قيماً متغيرة.
الحدود الجبرية: تعابير تجمع بين أعداد ومتغيرات بعمليات الجمع والطرح.
"""
    pathlib.Path(path).write_text(content, encoding="utf-8")


def test_full_workflow():
    # 0. Register a user and get token
    resp = client.post("/api/v1/auth/register", json={
        "username": "e2e_user",
        "email": "e2e@test.com",
        "password": "secret123",
        "full_name": "مستخدم اختبار",
        "role": "teacher",
    })
    assert resp.status_code == 200, f"Register failed: {resp.text}"
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("[OK] Registered user and got token")

    # 1. Create a sample txt file
    tmp_file = tempfile.mktemp(suffix=".txt")
    create_sample_txt(tmp_file)

    # 2. Upload
    with open(tmp_file, "rb") as f:
        resp = client.post(
            "/api/v1/exam-papers/upload",
            files={"file": ("math.txt", f, "text/plain")},
            data={"title": "ملزمة الرياضيات", "description": "الجزء الأول"},
            headers=headers,
        )
    assert resp.status_code == 200, f"Upload failed: {resp.text}"
    paper = resp.json()["paper"]
    paper_id = paper["id"]
    assert paper["owner_id"] is not None, "Expected owner_id to be set for authenticated upload"
    print(f"[OK] Uploaded paper id={paper_id} status={paper['status']} owner_id={paper['owner_id']}")

    # 3. List papers (owner only)
    resp = client.get("/api/v1/exam-papers", headers=headers)
    assert resp.status_code == 200
    assert any(p["id"] == paper_id for p in resp.json())
    print("[OK] List papers")

    # A different authenticated user must not see or access the owner's paper.
    resp = client.post("/api/v1/auth/register", json={
        "username": "e2e_other_user",
        "email": "e2e-other@test.com",
        "password": "secret123",
        "role": "student",
    })
    assert resp.status_code == 200, f"Second user registration failed: {resp.text}"
    other_headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}

    resp = client.get("/api/v1/exam-papers", headers=other_headers)
    assert resp.status_code == 200
    assert all(p["id"] != paper_id for p in resp.json()), "Other user must not see the paper"
    for method, path, kwargs in [
        ("get", f"/api/v1/exam-papers/{paper_id}", {}),
        ("get", f"/api/v1/exam-papers/{paper_id}/contents", {}),
        ("get", f"/api/v1/exam-papers/{paper_id}/attempts", {}),
        ("post", f"/api/v1/exam-papers/{paper_id}/process", {"json": {"paper_id": paper_id, "content_types": ["summary"]}}),
    ]:
        response = getattr(client, method)(path, headers=other_headers, **kwargs)
        assert response.status_code == 403, f"Other user should be denied for {path}: {response.status_code}"
    print("[OK] Paper ownership enforced for list/read/process/attempts")

    # 4. Process
    resp = client.post(
        f"/api/v1/exam-papers/{paper_id}/process",
        json={
            "paper_id": paper_id,
            "content_types": ["summary", "mind_map", "explanation", "illustration", "video_script"],
        },
        headers=headers,
    )
    assert resp.status_code == 200, f"Process failed: {resp.text}"
    data = resp.json()
    assert data["status"] == "processing", f"Expected queued processing, got {data['status']}"
    print("[OK] Processing queued")

    # The HTTP request returns before AI generation finishes. Poll the paper
    # status while the background task is running.
    deadline = time.time() + 120
    while time.time() < deadline:
        resp = client.get(f"/api/v1/exam-papers/{paper_id}", headers=headers)
        assert resp.status_code == 200
        if resp.json()["status"] in {"completed", "failed"}:
            break
        time.sleep(1)
    assert resp.json()["status"] == "completed", resp.text
    print("[OK] Background processing completed")

    # 5. Check contents
    resp = client.get(f"/api/v1/exam-papers/{paper_id}/contents", headers=headers)
    assert resp.status_code == 200
    contents = resp.json()
    types = {c["content_type"] for c in contents}
    print(f"[OK] Generated content types: {sorted(types)}")
    assert "summary" in types
    assert "mind_map" in types
    assert "video_script" in types

    # 6. Get specific content
    resp = client.get(f"/api/v1/exam-papers/{paper_id}/contents/summary", headers=headers)
    assert resp.status_code == 200
    assert "summary" in resp.json()["content_data"]
    print("[OK] Get summary content")

    # 7. Check logs
    resp = client.get(f"/api/v1/exam-papers/{paper_id}/logs", headers=headers)
    assert resp.status_code == 200
    logs = resp.json()
    assert len(logs) >= 3, f"Expected processing logs, got {len(logs)}"
    print(f"[OK] Processing logs: {len(logs)}")

    # 8. Get paper detail
    resp = client.get(f"/api/v1/exam-papers/{paper_id}", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"
    print("[OK] Paper detail shows completed")

    # 9. Update paper (owner authenticated)
    resp = client.patch(f"/api/v1/exam-papers/{paper_id}", json={"title": "ملزمة رياضيات محدثة"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["title"] == "ملزمة رياضيات محدثة"
    print("[OK] Update paper title")

    # 9b. Update without auth must be rejected
    resp = client.patch(f"/api/v1/exam-papers/{paper_id}", json={"title": "تعديل غير مصرح"})
    assert resp.status_code == 401, f"Expected 401 for unauthenticated update, got {resp.status_code}"
    print("[OK] Unauthenticated update rejected (401)")

    # 9c. Delete without auth must be rejected
    resp = client.delete(f"/api/v1/exam-papers/{paper_id}")
    assert resp.status_code == 401, f"Expected 401 for unauthenticated delete, got {resp.status_code}"
    print("[OK] Unauthenticated delete rejected (401)")

    # 10. Delete paper (owner authenticated)
    resp = client.delete(f"/api/v1/exam-papers/{paper_id}", headers=headers)
    assert resp.status_code == 200
    resp = client.get(f"/api/v1/exam-papers/{paper_id}", headers=headers)
    assert resp.status_code == 404
    print("[OK] Delete paper")

    os.remove(tmp_file)
    print("\n=== ALL TESTS PASSED ===")


if __name__ == "__main__":
    test_full_workflow()
