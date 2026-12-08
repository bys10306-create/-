from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Enum as SQLEnum, ForeignKey, JSON, Table, Index, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.core.database import Base


class PaperStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ContentType(str, enum.Enum):
    SUMMARY = "summary"
    MIND_MAP = "mind_map"
    EXPLANATION = "explanation"
    ILLUSTRATION = "illustration"
    VIDEO_SCRIPT = "video_script"
    QUIZ = "quiz"
    FLASHCARDS = "flashcards"
    NARRATION = "narration"


class ReviewStatus(str, enum.Enum):
    """Human review state of an AI generated content block."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EDITED = "edited"


class ExamPaper(Base):
    __tablename__ = "exam_papers"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    tags = Column(String(500), nullable=True)
    file_path = Column(String(500), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_size = Column(Integer, nullable=False)
    file_type = Column(String(50), nullable=False)
    status = Column(SQLEnum(PaperStatus), default=PaperStatus.UPLOADED, nullable=False)
    page_count = Column(Integer, nullable=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    owner = relationship("User", back_populates="papers")
    contents = relationship("PaperContent", back_populates="paper", cascade="all, delete-orphan")
    processing_logs = relationship("ProcessingLog", back_populates="paper", cascade="all, delete-orphan")
    attempts = relationship("ExamAttempt", back_populates="paper", cascade="all, delete-orphan")
    handwritten_submissions = relationship(
        "HandwrittenSubmission", back_populates="paper", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_exam_papers_owner_status", "owner_id", "status"),
    )


class PaperContent(Base):
    __tablename__ = "paper_contents"
    
    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("exam_papers.id", ondelete="CASCADE"), nullable=False)
    content_type = Column(SQLEnum(ContentType), nullable=False)
    content_data = Column(JSON, nullable=False)  # Flexible JSON storage for different content types
    original_text = Column(Text, nullable=True)  # Original extracted text for reference
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Human review state (human-in-the-loop)
    review_status = Column(SQLEnum(ReviewStatus), default=ReviewStatus.PENDING, nullable=False)
    reviewed_by = Column(
        Integer,
        # Named so the SQLite batch migration in 0005 can recreate the table.
        ForeignKey("users.id", ondelete="SET NULL", name="fk_paper_contents_reviewed_by"),
        nullable=True,
    )
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    review_note = Column(Text, nullable=True)
    ai_content_data = Column(JSON, nullable=True)  # Original AI output before editing

    # Relationships
    paper = relationship("ExamPaper", back_populates="contents")
    reviewer = relationship("User", foreign_keys=[reviewed_by])

    __table_args__ = (
        UniqueConstraint("paper_id", "content_type", name="uq_paper_contents_paper_type"),
        Index("ix_paper_contents_paper_id", "paper_id"),
        Index("ix_paper_contents_review_status", "paper_id", "review_status"),
    )


class ProcessingLog(Base):
    __tablename__ = "processing_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("exam_papers.id", ondelete="CASCADE"), nullable=False)
    step = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)  # started, completed, failed
    message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    paper = relationship("ExamPaper", back_populates="processing_logs")

    __table_args__ = (
        Index("ix_processing_logs_paper_id", "paper_id"),
    )


class ExamAttempt(Base):
    __tablename__ = "exam_attempts"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("exam_papers.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    score = Column(Integer, nullable=False, default=0)
    total = Column(Integer, nullable=False, default=0)
    passed = Column(Boolean, nullable=False, default=False)
    answers = Column(JSON, nullable=True)   # submitted answers
    results = Column(JSON, nullable=True)   # per-question grading results
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    paper = relationship("ExamPaper", back_populates="attempts")

    __table_args__ = (
        Index("ix_exam_attempts_paper_id", "paper_id"),
        Index("ix_exam_attempts_user_id", "user_id"),
    )

# Registers HandwrittenSubmission for ExamPaper.handwritten_submissions wherever this module is imported
# (API, Celery worker, migrations). It only imports Base, so there is no import cycle.
from app.models import handwritten  # noqa: E402,F401
