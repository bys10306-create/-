from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class HandwrittenSubmissionResponse(BaseModel):
    """Full view for the teacher who owns the paper."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    paper_id: int
    student_id: Optional[int] = None
    student_name: str
    page_count: int
    status: str
    error: Optional[str] = None
    transcript: Optional[List[Dict[str, Any]]] = None
    questions: Optional[List[Dict[str, Any]]] = None
    ai_total_score: Optional[float] = None
    total_score: Optional[float] = None
    max_score: Optional[float] = None
    feedback: Optional[str] = None
    requires_review: bool
    review_reasons: Optional[List[str]] = None
    segmentation: Optional[str] = None
    stats: Optional[Dict[str, Any]] = None
    score_overrides: Optional[Dict[str, float]] = None
    teacher_note: Optional[str] = None
    is_published: bool
    approved_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class StudentQuestionResult(BaseModel):
    question_id: str
    score: float
    max_score: float
    feedback: str = ""


class HandwrittenStudentResult(BaseModel):
    """What the student sees once the result is published."""

    id: int
    paper_id: int
    paper_title: str
    total_score: Optional[float] = None
    max_score: Optional[float] = None
    feedback: Optional[str] = None
    teacher_note: Optional[str] = None
    questions: List[StudentQuestionResult] = []
    created_at: Optional[datetime] = None


class HandwrittenReviewRequest(BaseModel):
    # {question_id: score} for the questions the teacher corrects; others keep the AI score.
    scores: Dict[str, float] = Field(default_factory=dict)
    note: Optional[str] = Field(default=None, max_length=4000)
    approve: bool = False


class GradingStatus(BaseModel):
    enabled: bool
    webhook: bool
    max_pages: int
