from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.routers.auth import get_current_user
from app.core.database import get_db
from app.models.question_bank import Question
from app.models.user import User
from app.schemas.question_bank import (
    AnswerRequest,
    AnswerResult,
    ImportResult,
    MockExamCreate,
    MockExamReport,
    MockExamSession,
    MockExamSubmit,
    MockExamSummary,
    QuestionCreate,
    QuestionResponse,
    QuestionUpdate,
    ReviewDecision,
    StudentStats,
    SubjectSummary,
    TrainingQuestion,
)
from app.services.question_bank_service import QuestionBankService

router = APIRouter(prefix="/question-bank", tags=["Question Bank"])

MAX_CSV_SIZE = 10 * 1024 * 1024  # 10MB is far beyond a question bank CSV


def _require_auth(current_user: Optional[User]) -> User:
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user


def _require_staff(current_user: Optional[User]) -> User:
    """Teachers and admins manage the question bank; students only train."""
    user = _require_auth(current_user)
    if user.role not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="Teacher or admin role required")
    return user


def _require_question(service: QuestionBankService, question_id: int) -> Question:
    question = service.get_question(question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    return question


def _ensure_owner_or_admin(question: Question, user: User) -> None:
    if user.role != "admin" and question.created_by != user.id:
        raise HTTPException(status_code=403, detail="You do not have permission on this question")


@router.post("/questions", response_model=QuestionResponse)
async def create_question(
    payload: QuestionCreate,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add one question. It starts as pending until a reviewer approves it."""
    user = _require_staff(current_user)
    service = QuestionBankService(db)
    try:
        question = service.create_question(payload, created_by=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return QuestionResponse.model_validate(question)


@router.post("/questions/import", response_model=ImportResult)
async def import_questions(
    file: UploadFile = File(...),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Bulk import questions from a CSV file. Bad rows are reported, not fatal.

    Required columns: subject, chapter, question_text, correct_answer.
    Optional: grade_level, branch, topic, source, year, difficulty,
    question_type, options (JSON list), explanation.
    """
    user = _require_staff(current_user)
    raw = await file.read()
    if len(raw) > MAX_CSV_SIZE:
        raise HTTPException(status_code=413, detail="CSV file too large")
    service = QuestionBankService(db)
    return service.import_csv(raw, created_by=user.id)


@router.get("/questions", response_model=List[QuestionResponse])
async def list_questions(
    subject: Optional[str] = Query(None),
    chapter: Optional[str] = Query(None),
    year: Optional[int] = Query(None),
    difficulty: Optional[str] = Query(None),
    question_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Browse the bank (staff only; students practice through /train)."""
    _require_staff(current_user)
    service = QuestionBankService(db)
    questions = service.list_questions(
        subject=subject,
        chapter=chapter,
        year=year,
        difficulty=difficulty,
        question_type=question_type,
        status=status,
        search=search,
        skip=skip,
        limit=limit,
    )
    return [QuestionResponse.model_validate(question) for question in questions]


@router.get("/questions/{question_id}", response_model=QuestionResponse)
async def get_question(
    question_id: int,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = _require_staff(current_user)
    service = QuestionBankService(db)
    question = _require_question(service, question_id)
    _ensure_owner_or_admin(question, user)
    return QuestionResponse.model_validate(question)


@router.patch("/questions/{question_id}", response_model=QuestionResponse)
async def update_question(
    question_id: int,
    payload: QuestionUpdate,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = _require_staff(current_user)
    service = QuestionBankService(db)
    question = _require_question(service, question_id)
    _ensure_owner_or_admin(question, user)
    try:
        question = service.update_question(question, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return QuestionResponse.model_validate(question)


@router.delete("/questions/{question_id}")
async def delete_question(
    question_id: int,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = _require_staff(current_user)
    service = QuestionBankService(db)
    question = _require_question(service, question_id)
    _ensure_owner_or_admin(question, user)
    service.delete_question(question)
    return {"message": "Question deleted"}


@router.post("/questions/{question_id}/approve", response_model=QuestionResponse)
async def approve_question(
    question_id: int,
    payload: ReviewDecision = ReviewDecision(),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Approve a pending question. The author cannot approve their own work."""
    user = _require_staff(current_user)
    service = QuestionBankService(db)
    question = _require_question(service, question_id)
    if user.role != "admin" and question.created_by == user.id:
        raise HTTPException(status_code=403, detail="You cannot review your own question")
    question = service.review(question, approve=True, reviewer=user, note=payload.note)
    return QuestionResponse.model_validate(question)


@router.post("/questions/{question_id}/reject", response_model=QuestionResponse)
async def reject_question(
    question_id: int,
    payload: ReviewDecision = ReviewDecision(),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = _require_staff(current_user)
    service = QuestionBankService(db)
    question = _require_question(service, question_id)
    if user.role != "admin" and question.created_by == user.id:
        raise HTTPException(status_code=403, detail="You cannot review your own question")
    question = service.review(question, approve=False, reviewer=user, note=payload.note)
    return QuestionResponse.model_validate(question)


@router.get("/subjects", response_model=List[SubjectSummary])
async def list_subjects(
    include_pending: bool = Query(False),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Subjects with question counts (pending counts only for staff)."""
    user = _require_auth(current_user)
    service = QuestionBankService(db)
    staff = user.role in ("teacher", "admin")
    return service.subjects_summary(include_pending=include_pending and staff)


@router.get("/train", response_model=TrainingQuestion)
async def get_training_question(
    subject: Optional[str] = Query(None),
    chapter: Optional[str] = Query(None),
    difficulty: Optional[str] = Query(None),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Serve one random approved question without its answer."""
    _require_auth(current_user)
    service = QuestionBankService(db)
    question = service.pick_training_question(subject=subject, chapter=chapter, difficulty=difficulty)
    if question is None:
        raise HTTPException(status_code=404, detail="No approved questions for this filter yet")
    return TrainingQuestion(
        id=question.id,
        subject=question.subject,
        grade_level=question.grade_level,
        branch=question.branch,
        chapter=question.chapter,
        topic=question.topic,
        difficulty=question.difficulty,
        question_type=question.question_type,
        question_text=question.question_text,
        options=question.options,
    )


@router.post("/train/{question_id}/answer", response_model=AnswerResult)
async def answer_question(
    question_id: int,
    payload: AnswerRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Grade one answer and return the explanation with the result."""
    user = _require_auth(current_user)
    service = QuestionBankService(db)
    question = _require_question(service, question_id)
    if question.status != "approved" and user.role not in ("teacher", "admin"):
        raise HTTPException(status_code=404, detail="Question not found")
    attempt = service.submit_answer(question, user, payload.answer)
    return AnswerResult(
        question_id=question.id,
        is_correct=attempt.is_correct,
        score=attempt.score,
        graded_by=attempt.graded_by,
        feedback=attempt.feedback,
        correct_answer=question.correct_answer,
        explanation=question.explanation,
    )


@router.get("/me/stats", response_model=StudentStats)
async def my_stats(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The current user's accuracy and weakest topics."""
    user = _require_auth(current_user)
    service = QuestionBankService(db)
    return service.student_stats(user.id)


# ---------------------------------------------------------------- Mock exams
def _training_payload(question: Question) -> TrainingQuestion:
    return TrainingQuestion(
        id=question.id,
        subject=question.subject,
        grade_level=question.grade_level,
        branch=question.branch,
        chapter=question.chapter,
        topic=question.topic,
        difficulty=question.difficulty,
        question_type=question.question_type,
        question_text=question.question_text,
        options=question.options,
    )


def _session_payload(service: QuestionBankService, exam) -> MockExamSession:
    return MockExamSession(
        id=exam.id,
        status=exam.status,
        subject=exam.subject,
        chapter=exam.chapter,
        difficulty=exam.difficulty,
        duration_minutes=exam.duration_minutes,
        question_count=exam.question_count,
        started_at=exam.started_at,
        expires_at=exam.expires_at,
        seconds_left=service.mock_exam_seconds_left(exam),
        questions=[_training_payload(question) for question in service.mock_exam_questions(exam)],
    )


def _exam_for_user(service: QuestionBankService, exam_id: int, user: User):
    try:
        return service.get_mock_exam(user, exam_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@router.post("/mock-exams", response_model=MockExamSession)
async def start_mock_exam(
    payload: MockExamCreate,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Start a timed mock exam from random approved questions."""
    user = _require_auth(current_user)
    service = QuestionBankService(db)
    try:
        exam = service.create_mock_exam(
            user,
            subject=payload.subject,
            chapter=payload.chapter,
            difficulty=payload.difficulty.value if payload.difficulty else None,
            question_count=payload.question_count,
            duration_minutes=payload.duration_minutes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return _session_payload(service, exam)


@router.get("/mock-exams", response_model=List[MockExamSummary])
async def list_mock_exams(
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = _require_auth(current_user)
    service = QuestionBankService(db)
    return [
        MockExamSummary(
            id=exam.id,
            subject=exam.subject,
            status=exam.status,
            score=exam.score,
            total=exam.total,
            percentage=round(exam.score / exam.total * 100, 1) if exam.total else 0.0,
            duration_minutes=exam.duration_minutes,
            started_at=exam.started_at,
            submitted_at=exam.submitted_at,
        )
        for exam in service.list_mock_exams(user)
    ]


@router.get("/mock-exams/{exam_id}", response_model=MockExamSession)
async def get_mock_exam(
    exam_id: int,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Resume an in-progress exam (questions are served without answers)."""
    user = _require_auth(current_user)
    service = QuestionBankService(db)
    exam = _exam_for_user(service, exam_id, user)
    return _session_payload(service, exam)


@router.post("/mock-exams/{exam_id}/submit", response_model=MockExamReport)
async def submit_mock_exam(
    exam_id: int,
    payload: MockExamSubmit,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Submit answers once; the timed report is stored and returned."""
    user = _require_auth(current_user)
    service = QuestionBankService(db)
    exam = _exam_for_user(service, exam_id, user)
    answers = {item.question_id: item.answer for item in payload.answers}
    try:
        report = service.submit_mock_exam(exam, user, answers)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return MockExamReport(**report)


@router.get("/mock-exams/{exam_id}/report", response_model=MockExamReport)
async def get_mock_exam_report(
    exam_id: int,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Review a submitted exam after the fact."""
    user = _require_auth(current_user)
    service = QuestionBankService(db)
    exam = _exam_for_user(service, exam_id, user)
    if exam.status == "in_progress" or exam.results is None:
        raise HTTPException(status_code=409, detail="Mock exam is not submitted yet")
    return MockExamReport(
        id=exam.id,
        status=exam.status,
        score=exam.score,
        total=exam.total,
        percentage=round(exam.score / exam.total * 100, 1) if exam.total else 0.0,
        submitted_at=exam.submitted_at,
        items=exam.results,
    )
