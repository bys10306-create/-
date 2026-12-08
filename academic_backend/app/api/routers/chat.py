"""Student chat: send a photo of an answer sheet, get an AI grade at once, object to a human.

The AI grades immediately. A human (teacher or admin) looks only when the student objects.
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.routers.auth import get_current_user
from app.api.routers.exam_papers import _ensure_paper_access, _require_auth
from app.core.database import get_db
from app.models.handwritten import ChatMessage, HandwrittenSubmission
from app.models.user import User
from app.schemas.handwritten import (
    ChatMessageResponse,
    ChatPaperOption,
    ChatQuestionResult,
    ChatResult,
    HandwrittenReviewRequest,
    HandwrittenSubmissionResponse,
    ObjectionRequest,
    ResolveRequest,
)
from app.services import handwritten_service as hw
from app.services.exam_paper_service import ExamPaperService
from app.services.subscription_service import SubscriptionService

router = APIRouter(prefix="/chat", tags=["Student chat"])

HELP_TEXT = (
    "أهلاً! اختر ملزمتك من القائمة، ثم أرفق صور ورقة إجاباتك المكتوبة بخط اليد "
    "وأرسلها، وسأصحّحها لك فوراً. إجابة كل سؤال تبدأ برقمه (1) أو (2) ... بحسب ترتيب أسئلة الاختبار."
)


def _require_reviewer(user: Optional[User]) -> User:
    user = _require_auth(user)
    if user.role not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="للمدقّقين من المعلمين والمشرفين فقط")
    return user


def _result(db: Session, sub: HandwrittenSubmission) -> ChatResult:
    quiz = ExamPaperService(db).get_quiz_questions(sub.paper_id)
    overrides = sub.score_overrides or {}
    questions = []
    for index, q in enumerate(sub.questions or []):
        qid = str(q.get("question_id"))
        text = str(quiz[index].get("question", "")) if index < len(quiz) else ""
        questions.append(ChatQuestionResult(
            question_id=qid, question=text,
            score=float(overrides.get(qid, q.get("total_score") or 0)),
            max_score=float(q.get("max_score") or 0),
            feedback=str(q.get("feedback") or ""),
        ))
    return ChatResult(
        id=sub.id, paper_id=sub.paper_id, paper_title=sub.paper_title, status=sub.status,
        total_score=sub.total_score, max_score=sub.max_score, feedback=sub.feedback,
        questions=questions, transcript=sub.transcript or [],
        review_reasons=sub.review_reasons or [],
        reviewed_by_human=sub.approved_by is not None, reviewer_note=sub.teacher_note,
        objection_status=sub.objection_status,
    )


def _message(db: Session, m: ChatMessage) -> ChatMessageResponse:
    result = None
    if m.kind == "result" and m.submission is not None:
        result = _result(db, m.submission)
    return ChatMessageResponse(
        id=m.id, role=m.role, kind=m.kind, content=m.content,
        submission_id=m.submission_id, result=result, created_at=m.created_at,
    )


@router.get("/papers", response_model=List[ChatPaperOption])
async def chat_papers(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The student's own papers that already have an exam, i.e. what a sheet can be graded against."""
    user = _require_auth(current_user)
    service = ExamPaperService(db)
    options = []
    for paper in service.get_papers(skip=0, limit=200, owner_id=user.id):
        count = len(service.get_quiz_questions(paper.id))
        if count:
            options.append(ChatPaperOption(id=paper.id, title=paper.title, question_count=count))
    return options


@router.get("/messages", response_model=List[ChatMessageResponse])
async def chat_messages(
    after_id: int = Query(0, ge=0),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = _require_auth(current_user)
    service = hw.HandwrittenService(db)
    # Webhook fallback: ask the grader about the sheet that is still being graded.
    pending = service.pending_chat_sheet(user.id)
    if pending is not None:
        await service.refresh_pending([pending])
    return [_message(db, m) for m in service.list_messages(user.id, after_id)]


@router.post("/messages", response_model=List[ChatMessageResponse], status_code=201)
async def send_message(
    text: str = Form(""),
    paper_id: Optional[int] = Form(None),
    files: List[UploadFile] = File(default=[]),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Send text, or photos of an answer sheet (with the paper to grade against)."""
    user = _require_auth(current_user)
    if user.role != "student":
        raise HTTPException(status_code=403, detail="الدردشة للطلاب فقط")
    text = text.strip()
    service = hw.HandwrittenService(db)

    if not files:
        if not text:
            raise HTTPException(status_code=400, detail="اكتب رسالة أو أرفق صور ورقتك")
        first = service.add_message(user.id, "student", "text", text)
        reply = service.add_message(user.id, "assistant", "text", HELP_TEXT)
        return [_message(db, first), _message(db, reply)]

    if paper_id is None:
        raise HTTPException(status_code=400, detail="اختر الملزمة التي تصحّح ورقتك عليها")
    if not hw.is_enabled():
        raise HTTPException(status_code=503, detail="خدمة التصحيح غير مفعّلة على الخادم")
    papers = ExamPaperService(db)
    paper = _ensure_paper_access(papers.get_paper(paper_id), user)
    quiz = papers.get_quiz_questions(paper_id)
    if not quiz:
        raise HTTPException(status_code=400, detail="هذه الملزمة ليس لها أسئلة اختبار بعد")
    if service.pending_chat_sheet(user.id) is not None:
        raise HTTPException(status_code=429, detail="انتظر انتهاء تصحيح ورقتك السابقة أولاً")

    images = await hw.read_images(files)
    billing = SubscriptionService(db)
    billing.enforce(user, "ai_generations")
    name = user.full_name or user.username
    sub = await service.create(paper, user, quiz, images, user, name, source="chat")
    billing.consume_ai_generation(user.id, 1)

    sent = service.add_message(
        user.id, "student", "sheet",
        text or f"أرسلتُ ورقتي ({len(images)} صفحة) في «{paper.title}»", sub.id)
    reply = service.add_message(
        user.id, "assistant", "text", "استلمتُ ورقتك وبدأتُ قراءتها وتصحيحها، سيظهر الرد هنا خلال لحظات.", sub.id)
    return [_message(db, sent), _message(db, reply)]


@router.post("/submissions/{submission_id}/objection", response_model=List[ChatMessageResponse])
async def object_to_grade(
    submission_id: int,
    data: ObjectionRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The student objects to the AI grade: a human reviewer will look at it."""
    user = _require_auth(current_user)
    service = hw.HandwrittenService(db)
    sub = service.get(submission_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    service.object_to_grade(sub, user, data.text)
    return [_message(db, m) for m in service.list_messages(user.id, 0)[-2:]]


# ---- reviewers (teachers / admins) ----

@router.get("/objections", response_model=List[HandwrittenSubmissionResponse])
async def open_objections(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_reviewer(current_user)
    return [HandwrittenSubmissionResponse.model_validate(s)
            for s in hw.HandwrittenService(db).list_open_objections()]


@router.post("/objections/{submission_id}/resolve", response_model=HandwrittenSubmissionResponse)
async def resolve_objection(
    submission_id: int,
    data: ResolveRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Confirm or change the scores; the student is told the outcome in their chat."""
    reviewer = _require_reviewer(current_user)
    service = hw.HandwrittenService(db)
    sub = service.get(submission_id)
    if sub is None or sub.source != "chat":
        raise HTTPException(status_code=404, detail="Submission not found")
    sub = service.resolve_objection(sub, reviewer, data.scores, data.note)
    return HandwrittenSubmissionResponse.model_validate(sub)
