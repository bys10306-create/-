"""Client for grader_service and the handwritten submission workflow.

Flow: the teacher uploads photos of a student's sheet -> POST {GRADER_URL}/grade
(202 + job_id) -> the grader calls our webhook when done (signed with HMAC-SHA256),
or we poll GET /grade/{job_id} when the teacher opens the list -> teacher reviews.

Never log student text or images: only ids and statuses.
"""
import hashlib
import hmac
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Optional

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.exam_paper import ExamPaper
from app.models.handwritten import (
    PENDING_STATUSES,
    STATUS_APPROVED,
    STATUS_FAILED,
    STATUS_GRADED,
    STATUS_PROCESSING,
    STATUS_QUEUED,
    HandwrittenSubmission,
)
from app.models.user import User
from app.services.notification_service import NotificationService

logger = logging.getLogger(__name__)

TYPE_HANDWRITTEN_GRADED = "handwritten.graded"
EXTERNAL_PREFIX = "hw-"


class GraderError(Exception):
    """The grading service could not be reached or refused the request."""


def is_enabled() -> bool:
    return bool(settings.GRADER_URL and settings.GRADER_API_KEY)


def external_id(submission_id: int) -> str:
    return f"{EXTERNAL_PREFIX}{submission_id}"


def submission_id_from_external(value: Any) -> Optional[int]:
    text = str(value or "")
    if not text.startswith(EXTERNAL_PREFIX):
        return None
    try:
        return int(text[len(EXTERNAL_PREFIX):])
    except ValueError:
        return None


# ---- quiz -> grader questions ----

def _tf_text(value: Any) -> str:
    return "صح" if value is True or str(value).strip().lower() in {"true", "1", "صح", "صحيح"} else "خطأ"


def build_questions(quiz_questions: Iterable[dict]) -> list[dict]:
    """Turn the paper's quiz into grader QuestionSpec dicts (ids q1, q2... by quiz order)."""
    specs = []
    for index, q in enumerate(quiz_questions, start=1):
        qtype = q.get("type", "short")
        text = str(q.get("question", "")).strip()
        answer = q.get("answer")
        if qtype == "mcq":
            options = [str(o) for o in q.get("options") or []]
            if options:
                text += "\nالخيارات: " + " | ".join(options)
            model_answer = str(answer or "")
            rubric = [{"id": "choice", "max_points": 1,
                       "description": f"اختار الإجابة الصحيحة: {model_answer}"}]
        elif qtype == "true_false":
            model_answer = _tf_text(answer)
            text += "\n(صح أو خطأ)"
            rubric = [{"id": "verdict", "max_points": 1,
                       "description": f"الحكم الصحيح على العبارة هو: {model_answer}"}]
        else:
            model_answer = str(answer or "")
            keywords = [str(k) for k in q.get("keywords") or [] if str(k).strip()]
            desc = "الإجابة تعبّر عن المعنى الصحيح"
            if keywords:
                desc += " وتتضمن الأفكار: " + "، ".join(keywords)
            rubric = [{"id": "meaning", "max_points": 2, "description": desc}]
        specs.append({
            "id": f"q{index}",
            "text": text,
            "model_answer": model_answer or None,
            "rubric": rubric,
        })
    return specs


# ---- HTTP client ----

def _headers() -> dict:
    return {"X-API-Key": settings.GRADER_API_KEY}


async def submit_to_grader(ext_id: str, questions: list[dict], images: list[tuple[str, bytes, str]]) -> str:
    payload = {"external_id": ext_id, "language": "ar", "questions": questions}
    if settings.GRADER_CALLBACK_URL:
        payload["callback_url"] = settings.GRADER_CALLBACK_URL
    files = [("files", (name, data, ctype)) for name, data, ctype in images]
    try:
        async with httpx.AsyncClient(timeout=settings.GRADER_TIMEOUT_SECONDS) as client:
            r = await client.post(
                settings.GRADER_URL.rstrip("/") + "/grade",
                headers=_headers(),
                data={"payload": json.dumps(payload, ensure_ascii=False)},
                files=files,
            )
    except httpx.HTTPError as exc:
        raise GraderError("تعذّر الاتصال بخدمة التصحيح") from exc
    if r.status_code != 202:
        logger.warning("Grader refused submission %s: HTTP %s", ext_id, r.status_code)
        raise GraderError(f"خدمة التصحيح رفضت الطلب (HTTP {r.status_code})")
    job_id = (r.json() or {}).get("job_id")
    if not job_id:
        raise GraderError("خدمة التصحيح لم ترجع رقم مهمة")
    return str(job_id)


async def fetch_job(job_id: str) -> Optional[dict]:
    try:
        async with httpx.AsyncClient(timeout=settings.GRADER_TIMEOUT_SECONDS) as client:
            r = await client.get(settings.GRADER_URL.rstrip("/") + f"/grade/{job_id}", headers=_headers())
    except httpx.HTTPError:
        logger.warning("Polling grader job %s failed", job_id)
        return None
    if r.status_code == 404:
        return {"job_id": job_id, "status": "failed", "error": "المهمة غير موجودة في خدمة التصحيح"}
    if r.status_code != 200:
        return None
    data = r.json()
    # GET /grade/{id} uses "id"; the webhook payload uses "job_id".
    return {**data, "job_id": data.get("id", job_id)}


def verify_signature(body: bytes, header: Optional[str]) -> bool:
    """X-Signature: sha256=<hex HMAC-SHA256 of the raw body>, constant-time compare."""
    secret = settings.GRADER_WEBHOOK_SECRET
    if not secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header[len("sha256="):])


# ---- workflow ----

class HandwrittenService:
    def __init__(self, db: Session):
        self.db = db

    def get(self, submission_id: int) -> Optional[HandwrittenSubmission]:
        return self.db.query(HandwrittenSubmission).filter(HandwrittenSubmission.id == submission_id).first()

    def list_for_paper(self, paper_id: int) -> list[HandwrittenSubmission]:
        subs = (self.db.query(HandwrittenSubmission)
                .filter(HandwrittenSubmission.paper_id == paper_id)
                .order_by(HandwrittenSubmission.created_at.desc(), HandwrittenSubmission.id.desc())
                .all())
        # Sheets the teacher must look at first, then pending, then the rest.
        def rank(s: HandwrittenSubmission) -> int:
            if s.status == STATUS_GRADED and s.requires_review:
                return 0
            if s.status == STATUS_FAILED:
                return 1
            if s.status in PENDING_STATUSES:
                return 2
            return 3
        return sorted(subs, key=rank)

    def list_for_student(self, student_id: int) -> list[HandwrittenSubmission]:
        subs = (self.db.query(HandwrittenSubmission)
                .filter(HandwrittenSubmission.student_id == student_id)
                .order_by(HandwrittenSubmission.created_at.desc())
                .all())
        return [s for s in subs if s.is_published]

    async def create(
        self,
        paper: ExamPaper,
        teacher: User,
        quiz_questions: list[dict],
        images: list[tuple[str, bytes, str]],
        student: Optional[User],
        student_name: str,
    ) -> HandwrittenSubmission:
        sub = HandwrittenSubmission(
            paper_id=paper.id,
            teacher_id=teacher.id,
            student_id=student.id if student else None,
            student_name=student_name,
            page_count=len(images),
            status=STATUS_QUEUED,
        )
        self.db.add(sub)
        self.db.commit()
        self.db.refresh(sub)
        try:
            job_id = await submit_to_grader(external_id(sub.id), build_questions(quiz_questions), images)
        except GraderError as exc:
            # Nothing was queued: drop the row so the teacher simply uploads again.
            self.db.delete(sub)
            self.db.commit()
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        sub.grader_job_id = job_id
        self.db.commit()
        self.db.refresh(sub)
        logger.info("Handwritten submission %s queued as grader job %s", sub.id, job_id)
        return sub

    def apply_job(self, sub: HandwrittenSubmission, job: dict) -> bool:
        """Store a grader job state. Idempotent: a finished submission is never rewritten."""
        if sub.status in {STATUS_GRADED, STATUS_APPROVED, STATUS_FAILED}:
            return False
        if job.get("job_id") and sub.grader_job_id and str(job["job_id"]) != sub.grader_job_id:
            return False
        status = job.get("status")
        if status == "done":
            result = job.get("result") or {}
            sub.status = STATUS_GRADED
            sub.transcript = result.get("transcript") or []
            sub.questions = result.get("questions") or []
            sub.ai_total_score = result.get("total_score")
            sub.max_score = result.get("max_score")
            sub.feedback = result.get("feedback") or ""
            sub.requires_review = bool(result.get("requires_review", True))
            sub.review_reasons = result.get("review_reasons") or []
            sub.segmentation = result.get("segmentation")
            sub.stats = result.get("stats") or {}
            sub.error = None
        elif status == "failed":
            sub.status = STATUS_FAILED
            sub.error = str(job.get("error") or "فشل التصحيح")[:2000]
        elif status == "processing":
            sub.status = STATUS_PROCESSING
        else:
            return False
        self.db.commit()
        self.db.refresh(sub)
        logger.info("Handwritten submission %s is now %s", sub.id, sub.status)
        if sub.is_published:
            self._notify_student(sub)
        return True

    def handle_webhook(self, payload: dict) -> bool:
        if payload.get("kind") not in (None, "grade"):
            return False
        sub_id = submission_id_from_external(payload.get("external_id"))
        sub = self.get(sub_id) if sub_id is not None else None
        if sub is None:
            return False
        return self.apply_job(sub, payload)

    async def refresh_pending(self, subs: Iterable[HandwrittenSubmission]) -> None:
        """Webhook fallback: poll the grader for submissions still waiting."""
        if not is_enabled():
            return
        now = datetime.now(timezone.utc)
        interval = timedelta(seconds=settings.GRADER_POLL_INTERVAL_SECONDS)
        for sub in subs:
            if sub.status not in PENDING_STATUSES or not sub.grader_job_id:
                continue
            last = sub.last_polled_at
            if last is not None and last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            if last is not None and now - last < interval:
                continue
            sub.last_polled_at = now
            self.db.commit()
            job = await fetch_job(sub.grader_job_id)
            if job:
                self.apply_job(sub, job)

    def review(
        self,
        sub: HandwrittenSubmission,
        user: User,
        scores: dict[str, float],
        note: Optional[str],
        approve: bool,
    ) -> HandwrittenSubmission:
        if sub.status not in {STATUS_GRADED, STATUS_APPROVED}:
            raise HTTPException(status_code=409, detail="لا يمكن مراجعة ورقة لم يكتمل تصحيحها")
        limits = {str(q.get("question_id")): float(q.get("max_score") or 0) for q in sub.questions or []}
        overrides = dict(sub.score_overrides or {})
        for qid, score in scores.items():
            if qid not in limits:
                raise HTTPException(status_code=400, detail=f"سؤال غير موجود: {qid}")
            if not 0 <= score <= limits[qid]:
                raise HTTPException(status_code=400, detail=f"درجة {qid} يجب أن تكون بين 0 و{limits[qid]:g}")
            overrides[qid] = round(float(score), 2)
        sub.score_overrides = overrides
        if note is not None:
            sub.teacher_note = note
        was_published = sub.is_published
        if approve:
            sub.status = STATUS_APPROVED
            sub.approved_by = user.id
            sub.approved_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(sub)
        if sub.is_published and not was_published:
            self._notify_student(sub)
        return sub

    def _notify_student(self, sub: HandwrittenSubmission) -> None:
        if not sub.student_id:
            return
        title = sub.paper.title if sub.paper else ""
        NotificationService(self.db).create(
            user_id=sub.student_id,
            type=TYPE_HANDWRITTEN_GRADED,
            title="نتيجة ورقتك جاهزة",
            body=f"صُحّحت ورقتك في «{title}»: {sub.total_score:g} من {sub.max_score or 0:g}.",
            link="/exams",
        )
