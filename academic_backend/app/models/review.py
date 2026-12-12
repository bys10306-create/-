"""Course and instructor reviews (verified by enrollment)."""
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class ReviewStatus:
    VISIBLE = "visible"
    HIDDEN = "hidden"


class CourseReview(Base):
    __tablename__ = "course_reviews"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    enrollment_id = Column(Integer, ForeignKey("enrollments.id", ondelete="SET NULL"), nullable=True)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, nullable=True)
    status = Column(String(20), default=ReviewStatus.VISIBLE, nullable=False)
    hide_reason = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    course = relationship("Course")
    user = relationship("User")

    __table_args__ = (
        UniqueConstraint("course_id", "user_id", name="uq_course_reviews_course_user"),
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_course_reviews_rating"),
        Index("ix_course_reviews_course_status", "course_id", "status"),
    )


class InstructorReview(Base):
    __tablename__ = "instructor_reviews"

    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, nullable=True)
    status = Column(String(20), default=ReviewStatus.VISIBLE, nullable=False)
    hide_reason = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    teacher = relationship("User", foreign_keys=[teacher_id])
    user = relationship("User", foreign_keys=[user_id])

    __table_args__ = (
        UniqueConstraint("teacher_id", "user_id", name="uq_instructor_reviews_teacher_user"),
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_instructor_reviews_rating"),
        Index("ix_instructor_reviews_teacher_status", "teacher_id", "status"),
    )
