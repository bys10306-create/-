"""Ministry-exam question bank: questions, review state and student attempts.

Kept as plain String columns (like the chat tables) so the SQLite batch
migrations stay simple and the same schema works on PostgreSQL.
"""

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


# Question lifecycle (human-in-the-loop, same idea as paper contents).
QUESTION_STATUS_PENDING = "pending"
QUESTION_STATUS_APPROVED = "approved"
QUESTION_STATUS_REJECTED = "rejected"

QUESTION_TYPES = ("mcq", "true_false", "short_answer")
DIFFICULTIES = ("easy", "medium", "hard")
SOURCES = ("ministry", "custom")


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    # Curriculum placement
    subject = Column(String(100), nullable=False)          # رياضيات، فيزياء...
    grade_level = Column(String(50), nullable=False, default="السادس الإعدادي")
    branch = Column(String(50), nullable=True)             # علمي / أدبي
    chapter = Column(String(255), nullable=True)
    topic = Column(String(255), nullable=True)
    # Provenance: ministry exam year or custom question
    source = Column(String(20), nullable=False, default="custom")
    year = Column(Integer, nullable=True)
    difficulty = Column(String(10), nullable=False, default="medium")

    # Content
    question_type = Column(String(20), nullable=False, default="mcq")
    question_text = Column(Text, nullable=False)
    options = Column(JSON, nullable=True)                  # list[str] for mcq
    correct_answer = Column(JSON, nullable=False)          # str | bool | list
    explanation = Column(Text, nullable=True)

    # Review state
    status = Column(String(20), nullable=False, default=QUESTION_STATUS_PENDING)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    review_note = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    attempts = relationship("QuestionAttempt", back_populates="question", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_questions_subject_chapter", "subject", "chapter"),
        Index("ix_questions_status_subject", "status", "subject"),
        Index("ix_questions_year", "year"),
    )


class QuestionAttempt(Base):
    __tablename__ = "question_attempts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    question_id = Column(Integer, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    answer = Column(JSON, nullable=True)
    is_correct = Column(Boolean, nullable=False, default=False)
    score = Column(Float, nullable=False, default=0.0)
    # auto = exact match, lexical = offline text comparison, ai = semantic grading
    graded_by = Column(String(10), nullable=False, default="auto")
    feedback = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    question = relationship("Question", back_populates="attempts")

    __table_args__ = (
        Index("ix_question_attempts_user_id_id", "user_id", "id"),
        Index("ix_question_attempts_question_id", "question_id"),
    )


class PracticeExam(Base):
    """A timed mock exam: the questions are frozen at start time."""

    __tablename__ = "practice_exams"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject = Column(String(100), nullable=True)
    chapter = Column(String(255), nullable=True)
    difficulty = Column(String(10), nullable=True)
    question_count = Column(Integer, nullable=False, default=0)
    duration_minutes = Column(Integer, nullable=False, default=30)
    question_ids = Column(JSON, nullable=False)
    status = Column(String(20), nullable=False, default="in_progress")
    score = Column(Integer, nullable=False, default=0)
    total = Column(Integer, nullable=False, default=0)
    results = Column(JSON, nullable=True)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)
    submitted_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_practice_exams_user_id_id", "user_id", "id"),
    )
