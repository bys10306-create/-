"""Lesson video upload and playback: Range support, size limit, formats, storage billing."""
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
from app.core.database import init_db
from app.main import app
from app.services.subscription_service import SubscriptionService
from app.core.database import SessionLocal

client = TestClient(app)
init_db()

VIDEO = bytes(range(256)) * 40  # 10240 bytes, every offset distinguishable


def _teacher_lesson():
    suffix = uuid.uuid4().hex[:10]
    r = client.post("/api/v1/auth/register", json={
        "username": f"t_{suffix}", "email": f"{suffix}@example.com",
        "password": "secret123", "role": "teacher"})
    assert r.status_code == 200, r.text
    r = client.post("/api/v1/auth/login", data={"username": f"t_{suffix}", "password": "secret123"})
    if r.status_code != 200:
        r = client.post("/api/v1/auth/login", json={"username": f"t_{suffix}", "password": "secret123"})
    assert r.status_code == 200, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    me = client.get("/api/v1/auth/me", headers=headers).json()
    course = client.post("/api/v1/courses", json={"title": "فيديو"}, headers=headers).json()
    lesson = client.post(f"/api/v1/courses/{course['id']}/lessons",
                         json={"title": "درس", "video_type": "link"}, headers=headers).json()
    return headers, me["id"], course["id"], lesson["id"]


def _upload(headers, course_id, lesson_id, data=VIDEO, name="lesson.mp4"):
    return client.post(f"/api/v1/courses/{course_id}/lessons/{lesson_id}/video",
                       files={"file": (name, data, "video/mp4")}, headers=headers)


@pytest.fixture()
def uploaded():
    headers, user_id, course_id, lesson_id = _teacher_lesson()
    r = _upload(headers, course_id, lesson_id)
    assert r.status_code == 200, r.text
    yield r.json()["video_url"], headers, user_id, course_id, lesson_id
    client.delete(f"/api/v1/courses/{course_id}", headers=headers)


def test_video_supports_range_requests(uploaded):
    url = uploaded[0]
    r = client.get(url, headers={"Range": "bytes=100-199"})
    assert r.status_code == 206
    assert r.content == VIDEO[100:200]
    assert r.headers["content-range"] == f"bytes 100-199/{len(VIDEO)}"
    assert r.headers["accept-ranges"] == "bytes"
    assert r.headers["content-type"] == "video/mp4"


def test_video_open_ended_and_suffix_ranges(uploaded):
    url = uploaded[0]
    assert client.get(url, headers={"Range": "bytes=10000-"}).content == VIDEO[10000:]
    assert client.get(url, headers={"Range": "bytes=-40"}).content == VIDEO[-40:]


def test_video_full_and_unsatisfiable(uploaded):
    url = uploaded[0]
    full = client.get(url)
    assert full.status_code == 200 and full.content == VIDEO
    bad = client.get(url, headers={"Range": f"bytes={len(VIDEO)}-"})
    assert bad.status_code == 416
    assert bad.headers["content-range"] == f"bytes */{len(VIDEO)}"


def test_video_path_traversal_and_missing_are_404():
    assert client.get("/uploads/videos/..%2F..%2Fapp%2Fmain.py").status_code == 404
    assert client.get("/uploads/videos/nope.mp4").status_code == 404


def test_unplayable_formats_rejected():
    headers, _, course_id, lesson_id = _teacher_lesson()
    assert _upload(headers, course_id, lesson_id, name="lesson.mkv").status_code == 400
    assert _upload(headers, course_id, lesson_id, name="lesson.avi").status_code == 400


def test_oversized_video_rejected_and_not_kept(monkeypatch):
    headers, _, course_id, lesson_id = _teacher_lesson()
    monkeypatch.setattr(settings, "MAX_VIDEO_SIZE", 1000)
    before = set(os.listdir(os.path.join(settings.UPLOAD_DIR, "videos")))
    assert _upload(headers, course_id, lesson_id).status_code == 400
    assert set(os.listdir(os.path.join(settings.UPLOAD_DIR, "videos"))) == before


def test_replacing_video_bills_only_the_difference(uploaded):
    _, headers, user_id, course_id, lesson_id = uploaded
    db = SessionLocal()
    try:
        used = lambda: SubscriptionService(db).get_usage(user_id).storage_bytes  # noqa: E731
        start = used()
        assert _upload(headers, course_id, lesson_id, data=VIDEO[:4000]).status_code == 200
        db.expire_all()
        assert used() == start - len(VIDEO) + 4000
    finally:
        db.close()
