from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class UserSummary(BaseModel):
    id: int
    username: str
    full_name: Optional[str] = None
    role: str

    model_config = ConfigDict(from_attributes=True)


class ParentLinkCreate(BaseModel):
    student_id: int
    relationship: str = Field(default="guardian", max_length=50)


class ParentStudentLinkResponse(BaseModel):
    id: int
    parent_id: int
    student_id: int
    relationship: str
    status: str
    created_at: datetime
    accepted_at: Optional[datetime] = None
    parent: Optional[UserSummary] = None
    student: Optional[UserSummary] = None

    model_config = ConfigDict(from_attributes=True)


class ChildCourseProgress(BaseModel):
    """Progress of one child inside one course."""

    course_id: int
    course_title: str
    category: Optional[str] = None
    level: Optional[str] = None
    instructor_name: Optional[str] = None
    status: str = "active"
    progress_percent: int = 0
    completed_lessons: int = 0
    total_lessons: int = 0
    total_watch_time_seconds: int = 0
    enrolled_at: Optional[datetime] = None
    last_activity_at: Optional[datetime] = None


class ChildReport(BaseModel):
    """Full report of a single child for the linked parent."""

    student: UserSummary
    link_id: int
    relationship: str
    linked_at: datetime
    total_courses: int = 0
    completed_courses: int = 0
    average_progress: int = 0
    total_watch_time_seconds: int = 0
    total_completed_lessons: int = 0
    total_lessons: int = 0
    last_activity_at: Optional[datetime] = None
    generated_at: datetime
    courses: List[ChildCourseProgress] = []


class ChildOverview(BaseModel):
    """Compact per-child summary used in the parent dashboard."""

    link_id: int
    relationship: str
    student: UserSummary
    total_courses: int = 0
    completed_courses: int = 0
    average_progress: int = 0
    total_watch_time_seconds: int = 0
    last_activity_at: Optional[datetime] = None


class ParentOverview(BaseModel):
    """Aggregated dashboard payload for the whole parent account."""

    parent: UserSummary
    children_count: int = 0
    total_courses: int = 0
    completed_courses: int = 0
    average_progress: int = 0
    total_watch_time_seconds: int = 0
    last_activity_at: Optional[datetime] = None
    generated_at: datetime
    children: List[ChildOverview] = []
