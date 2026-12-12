from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class QuestionType(str, Enum):
    MCQ = "mcq"
    TRUE_FALSE = "true_false"
    SHORT_ANSWER = "short_answer"


class Difficulty(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class QuestionSource(str, Enum):
    MINISTRY = "ministry"
    CUSTOM = "custom"


class QuestionStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class QuestionBase(BaseModel):
    subject: str = Field(..., min_length=1, max_length=100)
    grade_level: str = Field("السادس الإعدادي", max_length=50)
    branch: Optional[str] = Field(None, max_length=50)
    chapter: Optional[str] = Field(None, max_length=255)
    topic: Optional[str] = Field(None, max_length=255)
    source: QuestionSource = QuestionSource.CUSTOM
    year: Optional[int] = Field(None, ge=1960, le=2100)
    difficulty: Difficulty = Difficulty.MEDIUM
    question_type: QuestionType = QuestionType.MCQ
    question_text: str = Field(..., min_length=1)
    options: Optional[List[str]] = None
    correct_answer: Any = None
    explanation: Optional[str] = None

    @field_validator("options")
    @classmethod
    def validate_options(cls, value: Optional[List[str]]) -> Optional[List[str]]:
        if value is not None and len(value) < 2:
            raise ValueError("options must contain at least two choices")
        return value


class QuestionCreate(QuestionBase):
    pass


class QuestionUpdate(BaseModel):
    subject: Optional[str] = Field(None, min_length=1, max_length=100)
    grade_level: Optional[str] = Field(None, max_length=50)
    branch: Optional[str] = None
    chapter: Optional[str] = None
    topic: Optional[str] = None
    source: Optional[QuestionSource] = None
    year: Optional[int] = Field(None, ge=1960, le=2100)
    difficulty: Optional[Difficulty] = None
    question_type: Optional[QuestionType] = None
    question_text: Optional[str] = Field(None, min_length=1)
    options: Optional[List[str]] = None
    correct_answer: Any = None
    explanation: Optional[str] = None


class QuestionResponse(QuestionBase):
    id: int
    status: QuestionStatus
    created_by: Optional[int] = None
    reviewed_by: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    review_note: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TrainingQuestion(BaseModel):
    """A question served to a student: the answer and explanation are hidden."""

    id: int
    subject: str
    grade_level: str
    branch: Optional[str] = None
    chapter: Optional[str] = None
    topic: Optional[str] = None
    difficulty: Difficulty
    question_type: QuestionType
    question_text: str
    options: Optional[List[str]] = None


class AnswerRequest(BaseModel):
    answer: Any = None


class AnswerResult(BaseModel):
    question_id: int
    is_correct: bool
    score: float
    graded_by: str
    feedback: Optional[str] = None
    correct_answer: Any = None
    explanation: Optional[str] = None


class ReviewDecision(BaseModel):
    note: Optional[str] = Field(None, max_length=2000)


class ImportRowError(BaseModel):
    row: int
    message: str


class ImportResult(BaseModel):
    created: int = 0
    skipped: int = 0
    errors: List[ImportRowError] = []


class SubjectSummary(BaseModel):
    subject: str
    approved: int
    pending: int


class WeakTopic(BaseModel):
    subject: str
    topic: Optional[str] = None
    attempts: int
    correct: int
    accuracy: float


class StudentStats(BaseModel):
    attempts: int
    correct: int
    accuracy: float
    weak_topics: List[WeakTopic] = []


# ---------------------------------------------------------------- Mock exams
class MockExamCreate(BaseModel):
    subject: Optional[str] = None
    chapter: Optional[str] = None
    difficulty: Optional[Difficulty] = None
    question_count: int = Field(10, ge=1, le=50)
    duration_minutes: int = Field(30, ge=1, le=180)


class MockExamSession(BaseModel):
    id: int
    status: str
    subject: Optional[str] = None
    chapter: Optional[str] = None
    difficulty: Optional[str] = None
    duration_minutes: int
    question_count: int
    started_at: Optional[datetime] = None
    expires_at: datetime
    seconds_left: int
    questions: List[TrainingQuestion] = []


class MockExamAnswer(BaseModel):
    question_id: int
    answer: Any = None


class MockExamSubmit(BaseModel):
    answers: List[MockExamAnswer] = []


class MockExamReportItem(BaseModel):
    question_id: int
    subject: str
    chapter: Optional[str] = None
    question_text: str
    options: Optional[List[str]] = None
    correct_answer: Any = None
    explanation: Optional[str] = None
    student_answer: Any = None
    is_correct: bool
    score: float
    feedback: Optional[str] = None
    graded_by: Optional[str] = None


class MockExamReport(BaseModel):
    id: int
    status: str
    score: int
    total: int
    percentage: float
    submitted_at: Optional[datetime] = None
    items: List[MockExamReportItem] = []


class MockExamSummary(BaseModel):
    id: int
    subject: Optional[str] = None
    status: str
    score: int
    total: int
    percentage: float
    duration_minutes: int
    started_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
