"""Question bank: CRUD, review workflow, CSV import, training and grading."""

import csv
import io
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any, List, Optional, Tuple

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models.question_bank import (
    DIFFICULTIES,
    QUESTION_STATUS_APPROVED,
    QUESTION_STATUS_PENDING,
    QUESTION_STATUS_REJECTED,
    QUESTION_TYPES,
    PracticeExam,
    Question,
    QuestionAttempt,
)
from app.models.user import User
from app.schemas.question_bank import (
    ImportResult,
    ImportRowError,
    QuestionCreate,
    QuestionUpdate,
    StudentStats,
    SubjectSummary,
    WeakTopic,
)

# Arabic letters that are written differently but read the same.
_AR_DIACRITICS = re.compile(r"[\u0617-\u061A\u064B-\u0652\u0670\u0640]")
_AR_NORMALIZE = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})


def normalize_arabic(text: str) -> str:
    """Lowercase, strip diacritics and unify Arabic letter variants."""
    text = str(text).strip().lower()
    text = _AR_DIACRITICS.sub("", text)
    return text.translate(_AR_NORMALIZE)


def _tokens(text: str) -> set:
    return {token for token in re.split(r"[\s،,.;:!?؟()\[\]{}\"'«»]+", normalize_arabic(text)) if token}


def _bool_answer(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    text = normalize_arabic(value)
    if text in ("true", "صح", "صحيح", "نعم", "1"):
        return True
    if text in ("false", "خطا", "خطأ", "لا", "0"):
        return False
    return None


class QuestionBankService:
    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------ CRUD
    def _validate_content(self, data: dict) -> None:
        qtype = data.get("question_type")
        options = data.get("options")
        correct = data.get("correct_answer")
        if qtype not in QUESTION_TYPES:
            raise ValueError(f"question_type must be one of {QUESTION_TYPES}")
        if data.get("difficulty") not in DIFFICULTIES:
            raise ValueError(f"difficulty must be one of {DIFFICULTIES}")
        if qtype == "mcq":
            if not options or len(options) < 2:
                raise ValueError("mcq questions require at least two options")
            if correct is None:
                raise ValueError("mcq questions require a correct_answer (0-based option index)")
            try:
                index = int(correct)
            except (TypeError, ValueError):
                raise ValueError("mcq correct_answer must be the 0-based option index")
            if index < 0 or index >= len(options):
                raise ValueError("mcq correct_answer index is out of range")
        elif qtype == "true_false":
            if _bool_answer(correct) is None:
                raise ValueError("true_false correct_answer must be true or false")
        elif qtype == "short_answer":
            if not isinstance(correct, str) or not correct.strip():
                raise ValueError("short_answer questions require a non-empty text correct_answer")

    def create_question(self, data: QuestionCreate, created_by: Optional[int]) -> Question:
        payload = data.model_dump()
        payload["source"] = data.source.value
        payload["difficulty"] = data.difficulty.value
        payload["question_type"] = data.question_type.value
        self._validate_content(payload)
        question = Question(**payload, created_by=created_by, status=QUESTION_STATUS_PENDING)
        self.db.add(question)
        self.db.commit()
        self.db.refresh(question)
        return question

    def get_question(self, question_id: int) -> Optional[Question]:
        return self.db.query(Question).filter(Question.id == question_id).first()

    def update_question(self, question: Question, data: QuestionUpdate) -> Question:
        changes = data.model_dump(exclude_unset=True)
        for key in ("source", "difficulty", "question_type"):
            if changes.get(key) is not None:
                changes[key] = getattr(changes[key], "value", changes[key])
        merged = {
            "question_type": question.question_type,
            "options": question.options,
            "correct_answer": question.correct_answer,
            "difficulty": question.difficulty,
        }
        merged.update({k: v for k, v in changes.items() if v is not None})
        self._validate_content(merged)
        for key, value in changes.items():
            if value is not None:
                setattr(question, key, value)
        self.db.commit()
        self.db.refresh(question)
        return question

    def delete_question(self, question: Question) -> None:
        self.db.delete(question)
        self.db.commit()

    def list_questions(
        self,
        *,
        subject: Optional[str] = None,
        chapter: Optional[str] = None,
        year: Optional[int] = None,
        difficulty: Optional[str] = None,
        question_type: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Question]:
        query = self.db.query(Question)
        if subject:
            query = query.filter(Question.subject == subject)
        if chapter:
            query = query.filter(Question.chapter == chapter)
        if year:
            query = query.filter(Question.year == year)
        if difficulty:
            query = query.filter(Question.difficulty == difficulty)
        if question_type:
            query = query.filter(Question.question_type == question_type)
        if status:
            query = query.filter(Question.status == status)
        if search:
            query = query.filter(Question.question_text.ilike(f"%{search}%"))
        return query.order_by(Question.id.desc()).offset(skip).limit(limit).all()

    # ------------------------------------------------------------- Review flow
    def review(self, question: Question, approve: bool, reviewer: User, note: Optional[str]) -> Question:
        question.status = QUESTION_STATUS_APPROVED if approve else QUESTION_STATUS_REJECTED
        question.reviewed_by = reviewer.id
        question.reviewed_at = datetime.now(timezone.utc)
        question.review_note = note
        self.db.commit()
        self.db.refresh(question)
        return question

    # -------------------------------------------------------------- CSV import
    CSV_COLUMNS = ("subject", "chapter", "question_text", "correct_answer")

    def import_csv(self, raw: bytes, created_by: Optional[int]) -> ImportResult:
        text = raw.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        result = ImportResult()
        if not reader.fieldnames:
            result.errors.append(ImportRowError(row=0, message="CSV file is empty"))
            return result
        missing = [column for column in self.CSV_COLUMNS if column not in reader.fieldnames]
        if missing:
            result.errors.append(
                ImportRowError(row=0, message=f"missing columns: {', '.join(missing)}")
            )
            return result

        for index, row in enumerate(reader, start=2):
            try:
                options = None
                if row.get("options"):
                    options = json.loads(row["options"])
                    if not isinstance(options, list):
                        raise ValueError("options must be a JSON list")
                correct: Any = (row.get("correct_answer") or "").strip()
                qtype = (row.get("question_type") or "mcq").strip()
                if qtype == "mcq":
                    correct = int(correct)
                elif qtype == "true_false":
                    correct = _bool_answer(correct)
                data = QuestionCreate(
                    subject=(row.get("subject") or "").strip(),
                    grade_level=(row.get("grade_level") or "السادس الإعدادي").strip(),
                    branch=(row.get("branch") or "").strip() or None,
                    chapter=(row.get("chapter") or "").strip() or None,
                    topic=(row.get("topic") or "").strip() or None,
                    source=(row.get("source") or "custom").strip(),
                    year=int(row["year"]) if (row.get("year") or "").strip() else None,
                    difficulty=(row.get("difficulty") or "medium").strip(),
                    question_type=qtype,
                    question_text=(row.get("question_text") or "").strip(),
                    options=options,
                    correct_answer=correct,
                    explanation=(row.get("explanation") or "").strip() or None,
                )
                self.create_question(data, created_by=created_by)
                result.created += 1
            except Exception as exc:  # report the row, keep importing
                result.skipped += 1
                result.errors.append(ImportRowError(row=index, message=str(exc)[:300]))
        return result

    # ---------------------------------------------------------------- Training
    def pick_training_question(
        self,
        *,
        subject: Optional[str] = None,
        chapter: Optional[str] = None,
        difficulty: Optional[str] = None,
    ) -> Optional[Question]:
        query = self.db.query(Question).filter(Question.status == QUESTION_STATUS_APPROVED)
        if subject:
            query = query.filter(Question.subject == subject)
        if chapter:
            query = query.filter(Question.chapter == chapter)
        if difficulty:
            query = query.filter(Question.difficulty == difficulty)
        return query.order_by(func.random()).first()

    def grade(self, question: Question, answer: Any) -> Tuple[bool, float, str, Optional[str]]:
        """Return (is_correct, score 0..1, graded_by, feedback)."""
        qtype = question.question_type
        correct = question.correct_answer

        if qtype == "mcq":
            expected_index = int(correct)
            options = question.options or []
            given_index: Optional[int] = None
            if isinstance(answer, int):
                given_index = answer
            elif isinstance(answer, str):
                normalized = normalize_arabic(answer)
                for i, option in enumerate(options):
                    if normalize_arabic(option) == normalized:
                        given_index = i
                        break
                if given_index is None and answer.strip().isdigit():
                    given_index = int(answer.strip())
            ok = given_index == expected_index
            expected_text = options[expected_index] if expected_index < len(options) else str(correct)
            feedback = "إجابة صحيحة." if ok else f"الإجابة الصحيحة: {expected_text}"
            return ok, 1.0 if ok else 0.0, "auto", feedback

        if qtype == "true_false":
            expected = _bool_answer(correct)
            given = _bool_answer(answer)
            ok = given is not None and given == expected
            feedback = "إجابة صحيحة." if ok else (
                "الإجابة الصحيحة: صح" if expected else "الإجابة الصحيحة: خطأ"
            )
            return ok, 1.0 if ok else 0.0, "auto", feedback

        # short_answer: offline lexical comparison (AI grading can plug in later)
        expected_text = str(correct or "")
        expected_tokens = _tokens(expected_text)
        given_tokens = _tokens(answer if answer is not None else "")
        if not given_tokens or not expected_tokens:
            return False, 0.0, "lexical", f"الإجابة النموذجية: {expected_text}"
        overlap = len(expected_tokens & given_tokens) / len(expected_tokens)
        ok = overlap >= 0.6
        score = round(min(1.0, overlap), 2)
        feedback = (
            "إجابتك قريبة من الإجابة النموذجية."
            if ok
            else f"الإجابة النموذجية: {expected_text}"
        )
        return ok, score, "lexical", feedback

    def submit_answer(self, question: Question, user: User, answer: Any) -> QuestionAttempt:
        is_correct, score, graded_by, feedback = self.grade(question, answer)
        attempt = QuestionAttempt(
            user_id=user.id,
            question_id=question.id,
            answer=answer,
            is_correct=is_correct,
            score=score,
            graded_by=graded_by,
            feedback=feedback,
        )
        self.db.add(attempt)
        self.db.commit()
        self.db.refresh(attempt)
        return attempt

    # ------------------------------------------------------------------- Stats
    def student_stats(self, user_id: int) -> StudentStats:
        attempts = self.db.query(QuestionAttempt).filter(QuestionAttempt.user_id == user_id).count()
        correct = (
            self.db.query(QuestionAttempt)
            .filter(QuestionAttempt.user_id == user_id, QuestionAttempt.is_correct.is_(True))
            .count()
        )
        rows = (
            self.db.query(
                Question.subject,
                Question.topic,
                func.count(QuestionAttempt.id),
                func.sum(case((QuestionAttempt.is_correct.is_(True), 1), else_=0)),
            )
            .join(Question, Question.id == QuestionAttempt.question_id)
            .filter(QuestionAttempt.user_id == user_id)
            .group_by(Question.subject, Question.topic)
            .all()
        )
        weak: List[WeakTopic] = []
        for subject, topic, total, ok in rows:
            total = int(total or 0)
            ok = int(ok or 0)
            if total == 0:
                continue
            accuracy = ok / total
            weak.append(
                WeakTopic(subject=subject, topic=topic, attempts=total, correct=ok, accuracy=round(accuracy, 2))
            )
        weak.sort(key=lambda item: (item.accuracy, -item.attempts))
        return StudentStats(
            attempts=attempts,
            correct=correct,
            accuracy=round(correct / attempts, 2) if attempts else 0.0,
            weak_topics=weak,
        )

    def subjects_summary(self, include_pending: bool) -> List[SubjectSummary]:
        query = self.db.query(
            Question.subject,
            Question.status,
            func.count(Question.id),
        ).group_by(Question.subject, Question.status)
        buckets: dict = {}
        for subject, status, count in query.all():
            if status == QUESTION_STATUS_PENDING and not include_pending:
                continue
            entry = buckets.setdefault(subject, {"approved": 0, "pending": 0})
            if status == QUESTION_STATUS_APPROVED:
                entry["approved"] += count
            elif status == QUESTION_STATUS_PENDING:
                entry["pending"] += count
        return [
            SubjectSummary(subject=subject, approved=v["approved"], pending=v["pending"])
            for subject, v in sorted(buckets.items())
        ]

    # --------------------------------------------------------------- Mock exams
    @staticmethod
    def _as_utc(value: Optional[datetime]) -> Optional[datetime]:
        """SQLite returns naive datetimes; treat them as UTC consistently."""
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def mock_exam_questions(self, exam: PracticeExam) -> List[Question]:
        ids = [int(item) for item in (exam.question_ids or [])]
        if not ids:
            return []
        found = {question.id: question for question in self.db.query(Question).filter(Question.id.in_(ids)).all()}
        return [found[question_id] for question_id in ids if question_id in found]

    def create_mock_exam(
        self,
        user: User,
        *,
        subject: Optional[str] = None,
        chapter: Optional[str] = None,
        difficulty: Optional[str] = None,
        question_count: int = 10,
        duration_minutes: int = 30,
    ) -> PracticeExam:
        query = self.db.query(Question).filter(Question.status == QUESTION_STATUS_APPROVED)
        if subject:
            query = query.filter(Question.subject == subject)
        if chapter:
            query = query.filter(Question.chapter == chapter)
        if difficulty:
            query = query.filter(Question.difficulty == difficulty)
        picked = query.order_by(func.random()).limit(question_count).all()
        if not picked:
            raise ValueError("No approved questions for this filter yet")
        exam = PracticeExam(
            user_id=user.id,
            subject=subject,
            chapter=chapter,
            difficulty=difficulty,
            question_count=len(picked),
            duration_minutes=duration_minutes,
            question_ids=[question.id for question in picked],
            status="in_progress",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=duration_minutes),
        )
        self.db.add(exam)
        self.db.commit()
        self.db.refresh(exam)
        return exam

    def get_mock_exam(self, user: User, exam_id: int) -> PracticeExam:
        exam = self.db.query(PracticeExam).filter(PracticeExam.id == exam_id).first()
        if exam is None:
            raise LookupError("Mock exam not found")
        if exam.user_id != user.id and user.role != "admin":
            raise PermissionError("You do not have access to this mock exam")
        return exam

    def mock_exam_seconds_left(self, exam: PracticeExam) -> int:
        expires = self._as_utc(exam.expires_at)
        if expires is None:
            return 0
        return max(0, int((expires - datetime.now(timezone.utc)).total_seconds()))

    def submit_mock_exam(self, exam: PracticeExam, user: User, answers: dict) -> dict:
        """Grade a submitted exam and return the report payload."""
        if exam.status != "in_progress":
            raise ValueError("Mock exam was already submitted")
        items = []
        score = 0
        questions = self.mock_exam_questions(exam)
        for question in questions:
            answer = answers.get(question.id)
            is_correct, partial, graded_by, feedback = self.grade(question, answer)
            if answer is not None and answer != "":
                self.db.add(QuestionAttempt(
                    user_id=user.id,
                    question_id=question.id,
                    answer=answer,
                    is_correct=is_correct,
                    score=partial,
                    graded_by=graded_by,
                    feedback=feedback,
                ))
            if is_correct:
                score += 1
            items.append({
                "question_id": question.id,
                "subject": question.subject,
                "chapter": question.chapter,
                "question_type": question.question_type,
                "question_text": question.question_text,
                "options": question.options,
                "correct_answer": question.correct_answer,
                "explanation": question.explanation,
                "student_answer": answer,
                "is_correct": is_correct,
                "score": partial,
                "feedback": feedback,
                "graded_by": graded_by,
            })

        now = datetime.now(timezone.utc)
        expired = now > (self._as_utc(exam.expires_at) or now)
        exam.status = "expired" if expired else "submitted"
        exam.score = score
        exam.total = len(items)
        exam.results = items
        exam.submitted_at = now
        self.db.commit()
        self.db.refresh(exam)
        return {
            "id": exam.id,
            "status": exam.status,
            "score": exam.score,
            "total": exam.total,
            "percentage": round(exam.score / exam.total * 100, 1) if exam.total else 0.0,
            "submitted_at": exam.submitted_at,
            "items": items,
        }

    def list_mock_exams(self, user: User) -> List[PracticeExam]:
        return (
            self.db.query(PracticeExam)
            .filter(PracticeExam.user_id == user.id)
            .order_by(PracticeExam.id.desc())
            .limit(50)
            .all()
        )
