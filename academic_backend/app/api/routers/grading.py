"""Handwritten answer sheets: teacher upload, grader webhook, review, student results."""
import json
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.api.routers.auth import get_current_user
from app.api.routers.exam_papers import _ensure_paper_access, _require_auth
from app.core.config import settings
from app.core.database import get_db
from app.models.handwritten import HandwrittenSubmission
from app.models.user import User
from app.schemas.handwritten import (
    GradingStatus,
    HandwrittenReviewRequest,
    HandwrittenStudentResult,
    HandwrittenSubmissionResponse,
    StudentQuestionResult,
)
from app.services import handwritten_service as hw
from app.services.exam_paper_service import ExamPaperService
from app.services.subscription_service import SubscriptionService

router = APIRouter(prefix="/grading", tags=["Handwritten grading"])

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _to_response(sub: HandwrittenSubmission) -> HandwrittenSubmissionResponse:
    return HandwrittenSubmissionResponse.model_validate(sub)


def _require_enabled() -> None:
    if not hw.is_enabled():
        raise HTTPException(status_code=503, detail="خدمة تصحيح الأوراق المكتوبة غير مفعّلة على الخادم")


def _owned_submission(db: Session, submission_id: int, user: Optional[User]) -> HandwrittenSubmission:
    user = _require_auth(user)
    sub = hw.HandwrittenService(db).get(submission_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    _ensure_paper_access(sub.paper, user)
    return sub


@router.get("/status", response_model=GradingStatus)
async def grading_status():
    return GradingStatus(enabled=hw.is_enabled(), webhook=bool(settings.GRADER_CALLBACK_URL),
                         max_pages=settings.GRADER_MAX_PAGES)


@router.post("/papers/{paper_id}/submissions", response_model=HandwrittenSubmissionResponse, status_code=202)
async def submit_handwritten(
    paper_id: int,
    files: List[UploadFile] = File(...),
    student_name: str = Form(""),
    student_username: str = Form(""),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The paper's teacher uploads photos of one student's answer sheet for the paper's quiz."""
    user = _require_auth(current_user)
    if user.role not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="رفع أوراق الطلاب للمعلمين فقط")
    papers = ExamPaperService(db)
    paper = _ensure_paper_access(papers.get_paper(paper_id), user)
    _require_enabled()

    quiz = papers.get_quiz_questions(paper_id)
    if not quiz:
        raise HTTPException(status_code=400, detail="أنشئ أسئلة الاختبار لهذه الملزمة أولاً")

    student = None
    if student_username.strip():
        student = db.query(User).filter(User.username == student_username.strip()).first()
        if student is None or student.role != "student":
            raise HTTPException(status_code=404, detail="لا يوجد طالب بهذا الاسم")
    name = student_name.strip() or (student.full_name or student.username if student else "")
    if not name:
        raise HTTPException(status_code=400, detail="اكتب اسم الطالب")

    if not 1 <= len(files) <= settings.GRADER_MAX_PAGES:
        raise HTTPException(status_code=400, detail=f"ارفع من 1 إلى {settings.GRADER_MAX_PAGES} صور")
    images = []
    limit = settings.GRADER_MAX_IMAGE_MB * 1024 * 1024
    for f in files:
        ext = Path(f.filename or "").suffix.lower()
        if ext not in IMAGE_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"{f.filename}: الصيغ المقبولة JPG وPNG وWEBP")
        data = await f.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(status_code=413, detail=f"{f.filename}: أكبر من {settings.GRADER_MAX_IMAGE_MB} ميغابايت")
        if not data:
            raise HTTPException(status_code=400, detail=f"{f.filename}: ملف فارغ")
        images.append((f.filename or f"page{len(images) + 1}{ext}", data, f.content_type or "image/jpeg"))

    billing = SubscriptionService(db)
    billing.enforce(user, "ai_generations")
    sub = await hw.HandwrittenService(db).create(paper, user, quiz, images, student, name)
    billing.consume_ai_generation(user.id, 1)
    return _to_response(sub)


@router.get("/papers/{paper_id}/submissions", response_model=List[HandwrittenSubmissionResponse])
async def list_handwritten(
    paper_id: int,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Sheets of a paper: those needing review first. Pending ones are polled from the grader."""
    _ensure_paper_access(ExamPaperService(db).get_paper(paper_id), _require_auth(current_user))
    service = hw.HandwrittenService(db)
    subs = service.list_for_paper(paper_id)
    await service.refresh_pending(subs)
    return [_to_response(s) for s in service.list_for_paper(paper_id)]


@router.get("/submissions/{submission_id}", response_model=HandwrittenSubmissionResponse)
async def get_handwritten(
    submission_id: int,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = _owned_submission(db, submission_id, current_user)
    await hw.HandwrittenService(db).refresh_pending([sub])
    return _to_response(sub)


@router.post("/submissions/{submission_id}/review", response_model=HandwrittenSubmissionResponse)
async def review_handwritten(
    submission_id: int,
    data: HandwrittenReviewRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Correct question scores, add a note, and optionally approve (publishes to the student)."""
    sub = _owned_submission(db, submission_id, current_user)
    sub = hw.HandwrittenService(db).review(sub, current_user, data.scores, data.note, data.approve)
    return _to_response(sub)


@router.delete("/submissions/{submission_id}")
async def delete_handwritten(
    submission_id: int,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = _owned_submission(db, submission_id, current_user)
    db.delete(sub)
    db.commit()
    return {"message": "deleted"}


@router.get("/mine", response_model=List[HandwrittenStudentResult])
async def my_handwritten_results(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The student's published results (approved, or graded with nothing to review)."""
    user = _require_auth(current_user)
    out = []
    for sub in hw.HandwrittenService(db).list_for_student(user.id):
        overrides = sub.score_overrides or {}
        questions = [
            StudentQuestionResult(
                question_id=str(q.get("question_id")),
                score=float(overrides.get(str(q.get("question_id")), q.get("total_score") or 0)),
                max_score=float(q.get("max_score") or 0),
                feedback=str(q.get("feedback") or ""),
            )
            for q in sub.questions or []
        ]
        out.append(HandwrittenStudentResult(
            id=sub.id, paper_id=sub.paper_id, paper_title=sub.paper.title if sub.paper else "",
            total_score=sub.total_score, max_score=sub.max_score, feedback=sub.feedback,
            teacher_note=sub.teacher_note, questions=questions, created_at=sub.created_at,
        ))
    return out


@router.post("/webhook")
async def grader_webhook(request: Request, db: Session = Depends(get_db)):
    """Called by grader_service when a job finishes. Authenticated by HMAC signature only."""
    body = await request.body()
    if not hw.verify_signature(body, request.headers.get("X-Signature")):
        raise HTTPException(status_code=401, detail="invalid signature")
    try:
        payload = json.loads(body)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid JSON")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="invalid payload")
    applied = hw.HandwrittenService(db).handle_webhook(payload)
    return {"ok": True, "applied": applied}
