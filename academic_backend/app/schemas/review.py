"""Schemas for course and instructor reviews."""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ReviewCreate(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=4000)


class ReviewUpdate(BaseModel):
    rating: Optional[int] = Field(None, ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=4000)


class ReviewResponse(BaseModel):
    id: int
    course_id: Optional[int] = None
    teacher_id: Optional[int] = None
    user_id: int
    username: Optional[str] = None
    full_name: Optional[str] = None
    rating: int
    comment: Optional[str] = None
    status: str
    hide_reason: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ReviewListResponse(BaseModel):
    items: List[ReviewResponse]
    average_rating: float = 0
    ratings_count: int = 0


class HideReviewRequest(BaseModel):
    reason: str = Field(..., min_length=2, max_length=500)


class TeacherProfileResponse(BaseModel):
    teacher_id: int
    teacher_name: str
    average_rating: float = 0
    ratings_count: int = 0
    published_courses: int = 0
