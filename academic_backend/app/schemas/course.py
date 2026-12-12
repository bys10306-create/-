from typing import Optional, List
from pydantic import BaseModel, ConfigDict
from datetime import datetime


class LessonBase(BaseModel):
    title: str
    description: Optional[str] = None
    content: Optional[str] = None
    video_url: Optional[str] = None
    video_type: str = "link"
    order: int = 0
    duration: Optional[int] = None
    is_free: bool = False


class LessonCreate(LessonBase):
    course_id: int


class LessonUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    content: Optional[str] = None
    video_url: Optional[str] = None
    video_type: Optional[str] = None
    order: Optional[int] = None
    duration: Optional[int] = None
    is_free: Optional[bool] = None


class LessonResponse(LessonBase):
    id: int
    course_id: int
    summary: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProgressUpdate(BaseModel):
    progress_percent: float = 0
    last_position_seconds: int = 0
    watch_time_seconds: int = 0
    completed: bool = False


class LessonProgressResponse(BaseModel):
    id: int
    enrollment_id: int
    lesson_id: int
    progress_percent: int
    last_position_seconds: int
    watch_time_seconds: int
    completed: bool
    last_accessed_at: datetime
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class EnrollmentResponse(BaseModel):
    id: int
    course_id: int
    student_id: int
    status: str
    progress_percent: int
    enrolled_at: datetime
    completed_at: Optional[datetime] = None
    last_activity_at: datetime
    completed_lessons: int = 0
    total_lessons: int = 0
    lesson_progress: List[LessonProgressResponse] = []

    model_config = ConfigDict(from_attributes=True)


class LessonProgressReport(BaseModel):
    lesson_id: int
    title: str
    order: int
    duration: Optional[int] = None
    progress_percent: int = 0
    last_position_seconds: int = 0
    watch_time_seconds: int = 0
    completed: bool = False
    last_accessed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class CourseProgressReport(BaseModel):
    course_id: int
    course_title: str
    status: str
    progress_percent: int = 0
    completed_lessons: int = 0
    total_lessons: int = 0
    total_watch_time_seconds: int = 0
    last_activity_at: Optional[datetime] = None
    lessons: List[LessonProgressReport] = []


class TeacherStudentProgress(BaseModel):
    enrollment_id: int
    student_id: int
    username: str
    full_name: Optional[str] = None
    email: Optional[str] = None
    status: str
    progress_percent: int
    completed_lessons: int
    total_lessons: int
    total_watch_time_seconds: int
    enrolled_at: datetime
    last_activity_at: datetime
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class CourseAnalytics(BaseModel):
    course_id: int
    course_title: str
    total_lessons: int
    total_enrollments: int
    active_enrollments: int
    completed_enrollments: int
    average_progress: int
    total_watch_time_seconds: int
    total_completed_lessons: int
    last_activity_at: Optional[datetime] = None
    students: List[TeacherStudentProgress] = []

    model_config = ConfigDict(from_attributes=True)


class TeacherCourseSummary(BaseModel):
    course_id: int
    course_title: str
    is_published: bool
    total_lessons: int
    total_enrollments: int
    completed_enrollments: int
    average_progress: int
    total_watch_time_seconds: int
    last_activity_at: Optional[datetime] = None


class TeacherOverview(BaseModel):
    teacher_id: int
    teacher_name: str
    total_courses: int
    published_courses: int
    total_lessons: int
    total_students: int
    total_enrollments: int
    completed_enrollments: int
    average_progress: int
    total_watch_time_seconds: int
    last_activity_at: Optional[datetime] = None
    courses: List[TeacherCourseSummary] = []

    model_config = ConfigDict(from_attributes=True)


class CourseBase(BaseModel):
    title: str
    description: Optional[str] = None
    category: Optional[str] = None
    level: Optional[str] = None
    price: int = 0
    image_url: Optional[str] = None
    is_published: bool = False


class CourseCreate(CourseBase):
    pass


class CourseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    level: Optional[str] = None
    price: Optional[int] = None
    image_url: Optional[str] = None
    is_published: Optional[bool] = None


class CourseResponse(CourseBase):
    id: int
    instructor_id: Optional[int] = None
    average_rating: float = 0
    ratings_count: int = 0
    created_at: datetime
    updated_at: Optional[datetime] = None
    lessons: List[LessonResponse] = []

    model_config = ConfigDict(from_attributes=True)
