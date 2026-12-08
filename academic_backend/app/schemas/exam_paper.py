from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class PaperStatus(str, Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ContentType(str, Enum):
    SUMMARY = "summary"
    MIND_MAP = "mind_map"
    EXPLANATION = "explanation"
    ILLUSTRATION = "illustration"
    VIDEO_SCRIPT = "video_script"
    QUIZ = "quiz"
    FLASHCARDS = "flashcards"
    NARRATION = "narration"


class ExamPaperBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    tags: Optional[str] = None


class ExamPaperCreate(ExamPaperBase):
    pass


class ExamPaperUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    tags: Optional[str] = None


class ExamPaperResponse(ExamPaperBase):
    id: int
    file_name: str
    file_size: int
    file_type: str
    status: PaperStatus
    page_count: Optional[int] = None
    owner_id: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PaperContentBase(BaseModel):
    content_type: ContentType
    content_data: Dict[str, Any]
    original_text: Optional[str] = None


class PaperContentCreate(PaperContentBase):
    paper_id: int


class ReviewStatusEnum(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EDITED = "edited"


class PaperContentResponse(PaperContentBase):
    id: int
    paper_id: int
    created_at: datetime
    review_status: Optional[str] = None
    reviewed_by: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    review_note: Optional[str] = None
    ai_content_data: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class ReviewDecision(BaseModel):
    """Body of a human review decision on one AI content block."""

    note: Optional[str] = Field(None, max_length=2000)


class ReviewEdit(ReviewDecision):
    """Body of a human edit; the edited content replaces the AI content."""

    content_data: Dict[str, Any]
    original_text: Optional[str] = None


class ProcessingLogResponse(BaseModel):
    id: int
    paper_id: int
    step: str
    status: str
    message: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class UploadResponse(BaseModel):
    paper: ExamPaperResponse
    message: str = "File uploaded successfully"


class ProcessingRequest(BaseModel):
    paper_id: int
    content_types: List[ContentType] = [
        ContentType.SUMMARY,
        ContentType.MIND_MAP,
        ContentType.EXPLANATION,
        ContentType.ILLUSTRATION,
        ContentType.VIDEO_SCRIPT
    ]


class ProcessingResponse(BaseModel):
    paper_id: int
    status: PaperStatus
    message: str
    contents: List[PaperContentResponse] = []
    # Which background queue took the job: "celery" or "asyncio".
    queue: Optional[str] = None
    job_id: Optional[str] = None


class AnswerSubmission(BaseModel):
    index: int
    answer: Any = None


class GradeRequest(BaseModel):
    answers: List[AnswerSubmission] = []


class GradedQuestion(BaseModel):
    index: int
    question: str
    type: str
    model_answer: Any = None
    student_answer: Any = None
    score: float = 0.0
    correct: bool = False
    feedback: Optional[str] = None
    # auto = exact match, ai = semantic grading, lexical = offline fallback.
    graded_by: Optional[str] = None
    explanation: Optional[str] = None


class GradeResponse(BaseModel):
    paper_id: int
    attempt_id: Optional[int] = None
    score: int
    total: int
    passed: bool
    results: List[GradedQuestion] = []


class ExamAttemptResponse(BaseModel):
    id: int
    paper_id: int
    user_id: Optional[int] = None
    score: int
    total: int
    passed: bool
    created_at: datetime

    class Config:
        from_attributes = True