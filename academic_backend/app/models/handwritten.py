"""Handwritten answer sheets graded by the external grader_service.

The teacher who owns an exam paper photographs a student's answer sheet for the
paper's quiz. The images go straight to the grader and are never stored here.
"""
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base

# queued -> processing -> graded | failed ; graded -> approved (teacher)
STATUS_QUEUED = "queued"
STATUS_PROCESSING = "processing"
STATUS_GRADED = "graded"
STATUS_FAILED = "failed"
STATUS_APPROVED = "approved"
PENDING_STATUSES = {STATUS_QUEUED, STATUS_PROCESSING}


class HandwrittenSubmission(Base):
    __tablename__ = "handwritten_submissions"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("exam_papers.id", ondelete="CASCADE"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    # A student account when the sheet belongs to one; student_name is always kept for display.
    student_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    student_name = Column(String(255), nullable=False)
    page_count = Column(Integer, nullable=False, default=1)

    status = Column(String(20), nullable=False, default=STATUS_QUEUED)
    grader_job_id = Column(String(64), nullable=True, unique=True)
    error = Column(Text, nullable=True)

    # Grader output (see grader_service/app/schemas.py GradeResult).
    transcript = Column(JSON, nullable=True)
    questions = Column(JSON, nullable=True)
    ai_total_score = Column(Float, nullable=True)
    max_score = Column(Float, nullable=True)
    feedback = Column(Text, nullable=True)
    requires_review = Column(Boolean, nullable=False, default=True)
    review_reasons = Column(JSON, nullable=True)
    segmentation = Column(String(20), nullable=True)
    stats = Column(JSON, nullable=True)

    # Teacher review: {question_id: score} overriding the AI score of that question.
    score_overrides = Column(JSON, nullable=True)
    teacher_note = Column(Text, nullable=True)
    approved_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)

    # "teacher": uploaded by the paper's teacher. "chat": sent by the student in their own chat,
    # graded by the AI and shown at once; a human reviews only if the student objects.
    source = Column(String(10), nullable=False, default="teacher")
    objection_status = Column(String(10), nullable=True)  # None | open | resolved
    objection_text = Column(Text, nullable=True)
    objection_at = Column(DateTime(timezone=True), nullable=True)

    last_polled_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    paper = relationship("ExamPaper", back_populates="handwritten_submissions")

    __table_args__ = (
        Index("ix_handwritten_paper_status", "paper_id", "status"),
        Index("ix_handwritten_student_id", "student_id"),
    )

    @property
    def total_score(self) -> float | None:
        """AI score with the teacher's per-question overrides applied."""
        if not self.questions:
            return self.ai_total_score
        overrides = self.score_overrides or {}
        total = 0.0
        for q in self.questions:
            qid = str(q.get("question_id"))
            total += float(overrides.get(qid, q.get("total_score") or 0))
        return round(total, 2)

    @property
    def paper_title(self) -> str:
        return self.paper.title if self.paper else ""

    @property
    def is_published(self) -> bool:
        """Visible to the student.

        Chat sheets are shown as soon as the AI has graded them. Teacher sheets wait for the
        teacher unless the AI found nothing to double-check.
        """
        if self.source == "chat":
            return self.status in (STATUS_GRADED, STATUS_APPROVED)
        return self.status == STATUS_APPROVED or (
            self.status == STATUS_GRADED and not self.requires_review
        )


class ChatMessage(Base):
    """One message in a student's own chat (role: student | assistant | reviewer)."""

    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(10), nullable=False)
    # text | sheet | result | objection | resolved
    kind = Column(String(12), nullable=False, default="text")
    content = Column(Text, nullable=False, default="")
    submission_id = Column(Integer, ForeignKey("handwritten_submissions.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    submission = relationship("HandwrittenSubmission")

    __table_args__ = (Index("ix_chat_messages_user_id_id", "user_id", "id"),)
