import os
import shutil
import uuid
from pathlib import Path
from typing import Optional, List

from fastapi import HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from datetime import datetime, timezone

from app.models.course import Course, Lesson, Enrollment, LessonProgress
from app.models.user import User
from app.schemas.course import CourseCreate, CourseUpdate, LessonCreate, LessonUpdate, ProgressUpdate
from app.services.ai_service import ai_service


class CourseService:
    def __init__(self, db: Session):
        self.db = db
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.video_dir = self.upload_dir / "videos"
        self.video_dir.mkdir(parents=True, exist_ok=True)

    def _video_path_from_url(self, video_url: str | None) -> Path | None:
        if not video_url or not video_url.startswith("/uploads/"):
            return None
        relative_path = video_url.removeprefix("/uploads/")
        return self.upload_dir / Path(relative_path)

    def _remove_uploaded_video(self, lesson: Lesson) -> None:
        if lesson.video_type != "upload":
            return
        path = self._video_path_from_url(lesson.video_url)
        if path:
            try:
                path.unlink()
            except FileNotFoundError:
                pass

    # ---- Courses ----
    def create_course(self, data: CourseCreate, instructor_id: Optional[int] = None) -> Course:
        course = Course(**data.model_dump(), instructor_id=instructor_id)
        self.db.add(course)
        self.db.commit()
        self.db.refresh(course)
        return course

    def get_course(self, course_id: int) -> Optional[Course]:
        return self.db.query(Course).filter(Course.id == course_id).first()

    def get_courses(self, skip: int = 0, limit: int = 100, include_unpublished: bool = False) -> List[Course]:
        query = self.db.query(Course)
        if not include_unpublished:
            query = query.filter(Course.is_published == True)
        return query.order_by(Course.created_at.desc()).offset(skip).limit(limit).all()

    def update_course(self, course_id: int, data: CourseUpdate) -> Optional[Course]:
        course = self.get_course(course_id)
        if not course:
            return None
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(course, key, value)
        self.db.commit()
        self.db.refresh(course)
        return course

    def delete_course(self, course_id: int) -> bool:
        course = self.get_course(course_id)
        if not course:
            return False
        for lesson in course.lessons:
            self._remove_uploaded_video(lesson)
        self.db.delete(course)
        self.db.commit()
        return True

    # ---- Lessons ----
    def create_lesson(self, data: LessonCreate) -> Optional[Lesson]:
        course = self.get_course(data.course_id)
        if not course:
            return None
        lesson = Lesson(**data.model_dump())
        self.db.add(lesson)
        self.db.commit()
        self.db.refresh(lesson)
        return lesson

    def get_lesson(self, lesson_id: int) -> Optional[Lesson]:
        return self.db.query(Lesson).filter(Lesson.id == lesson_id).first()

    def get_lessons_by_course(self, course_id: int) -> List[Lesson]:
        return self.db.query(Lesson).filter(Lesson.course_id == course_id).order_by(Lesson.order).all()

    def enroll_student(self, course_id: int, student_id: int) -> Enrollment:
        course = self.get_course(course_id)
        if not course:
            raise HTTPException(status_code=404, detail="Course not found")
        if not course.is_published and course.instructor_id != student_id:
            raise HTTPException(status_code=403, detail="Course is not available for enrollment")

        enrollment = self.get_enrollment(course_id, student_id)
        if enrollment:
            return enrollment

        enrollment = Enrollment(
            course_id=course_id,
            student_id=student_id,
            status="active",
            progress_percent=0,
        )
        self.db.add(enrollment)
        self.db.commit()
        self.db.refresh(enrollment)
        return enrollment

    def get_enrollment(self, course_id: int, student_id: int) -> Enrollment | None:
        return self.db.query(Enrollment).filter(
            Enrollment.course_id == course_id,
            Enrollment.student_id == student_id,
        ).first()

    def get_enrollments(self, course_id: int) -> List[Enrollment]:
        return self.db.query(Enrollment).filter(
            Enrollment.course_id == course_id,
        ).order_by(Enrollment.last_activity_at.desc()).all()

    def _recalculate_enrollment(self, enrollment: Enrollment) -> None:
        lessons = self.db.query(Lesson).filter(Lesson.course_id == enrollment.course_id).all()
        total_lessons = len(lessons)
        if total_lessons == 0:
            enrollment.progress_percent = 0
            return

        lesson_ids = [lesson.id for lesson in lessons]
        completed_count = self.db.query(LessonProgress).filter(
            LessonProgress.enrollment_id == enrollment.id,
            LessonProgress.lesson_id.in_(lesson_ids),
            LessonProgress.completed.is_(True),
        ).count()
        enrollment.progress_percent = round(completed_count / total_lessons * 100)
        if completed_count == total_lessons:
            enrollment.status = "completed"
            enrollment.completed_at = enrollment.completed_at or datetime.now(timezone.utc)
        else:
            enrollment.status = "active"
            enrollment.completed_at = None

    def update_lesson_progress(
        self,
        course_id: int,
        lesson_id: int,
        student_id: int,
        data: ProgressUpdate,
    ) -> LessonProgress:
        course = self.get_course(course_id)
        if not course:
            raise HTTPException(status_code=404, detail="Course not found")
        lesson = self.get_lesson(lesson_id)
        if not lesson or lesson.course_id != course_id:
            raise HTTPException(status_code=404, detail="Lesson not found")

        enrollment = self.get_enrollment(course_id, student_id)
        if not enrollment:
            raise HTTPException(status_code=400, detail="Enroll in the course before tracking progress")

        progress = self.db.query(LessonProgress).filter(
            LessonProgress.enrollment_id == enrollment.id,
            LessonProgress.lesson_id == lesson_id,
        ).first()
        if not progress:
            progress = LessonProgress(
                enrollment_id=enrollment.id,
                lesson_id=lesson_id,
                progress_percent=0,
                last_position_seconds=0,
                watch_time_seconds=0,
                completed=False,
                last_accessed_at=datetime.now(timezone.utc),
            )
            self.db.add(progress)

        requested_percent = max(0, min(100, int(data.progress_percent)))
        if data.completed or requested_percent >= 100:
            progress.progress_percent = 100
            progress.completed = True
            progress.completed_at = progress.completed_at or datetime.now(timezone.utc)
        else:
            progress.progress_percent = max(progress.progress_percent, requested_percent)
            progress.completed = progress.progress_percent >= 100

        progress.last_position_seconds = max(progress.last_position_seconds, data.last_position_seconds)
        progress.watch_time_seconds = progress.watch_time_seconds + max(0, data.watch_time_seconds)
        progress.last_accessed_at = datetime.now(timezone.utc)
        enrollment.last_activity_at = progress.last_accessed_at
        self.db.flush()
        self._recalculate_enrollment(enrollment)
        self.db.commit()
        self.db.refresh(progress)
        return progress

    def get_lesson_progress(self, course_id: int, lesson_id: int, student_id: int) -> LessonProgress:
        enrollment = self.get_enrollment(course_id, student_id)
        if not enrollment:
            raise HTTPException(status_code=404, detail="Enrollment not found")
        progress = self.db.query(LessonProgress).filter(
            LessonProgress.enrollment_id == enrollment.id,
            LessonProgress.lesson_id == lesson_id,
        ).first()
        if not progress:
            raise HTTPException(status_code=404, detail="Progress not found")
        return progress

    def get_progress_report(self, course_id: int, student_id: int) -> dict:
        course = self.get_course(course_id)
        if not course:
            raise HTTPException(status_code=404, detail="Course not found")
        enrollment = self.get_enrollment(course_id, student_id)
        if not enrollment:
            raise HTTPException(status_code=404, detail="Enrollment not found")

        lessons = self.get_lessons_by_course(course_id)
        progress_by_lesson = {
            item.lesson_id: item
            for item in enrollment.lesson_progress
        }
        lesson_reports = []
        total_watch_time = 0
        for lesson in lessons:
            item = progress_by_lesson.get(lesson.id)
            if item:
                total_watch_time += item.watch_time_seconds or 0
            lesson_reports.append({
                "lesson_id": lesson.id,
                "title": lesson.title,
                "order": lesson.order,
                "duration": lesson.duration,
                "progress_percent": item.progress_percent if item else 0,
                "last_position_seconds": item.last_position_seconds if item else 0,
                "watch_time_seconds": item.watch_time_seconds if item else 0,
                "completed": item.completed if item else False,
                "last_accessed_at": item.last_accessed_at if item else None,
            })

        return {
            "course_id": course.id,
            "course_title": course.title,
            "status": enrollment.status,
            "progress_percent": enrollment.progress_percent,
            "completed_lessons": sum(1 for item in lesson_reports if item["completed"]),
            "total_lessons": len(lessons),
            "total_watch_time_seconds": total_watch_time,
            "last_activity_at": enrollment.last_activity_at,
            "lessons": lesson_reports,
        }

    def update_lesson(self, lesson_id: int, data: LessonUpdate) -> Optional[Lesson]:
        lesson = self.get_lesson(lesson_id)
        if not lesson:
            return None
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(lesson, key, value)
        self.db.commit()
        self.db.refresh(lesson)
        return lesson

    def delete_lesson(self, lesson_id: int) -> bool:
        lesson = self.get_lesson(lesson_id)
        if not lesson:
            return False
        self._remove_uploaded_video(lesson)
        self.db.delete(lesson)
        self.db.commit()
        return True

    def upload_lesson_video(self, lesson_id: int, file: UploadFile) -> Lesson:
        """Store a teacher-uploaded video and attach its public URL to a lesson."""
        lesson = self.get_lesson(lesson_id)
        if not lesson:
            raise HTTPException(status_code=404, detail="Lesson not found")

        extension = Path(file.filename or "").suffix.lower()
        if extension not in settings.ALLOWED_VIDEO_EXTENSIONS:
            raise HTTPException(status_code=400, detail="Video file type not allowed")

        too_large = HTTPException(status_code=400, detail="Video size exceeds maximum allowed size")
        if file.size is not None and file.size > settings.MAX_VIDEO_SIZE:
            raise too_large

        video_name = f"{uuid.uuid4()}{extension}"
        video_path = self.video_dir / video_name
        # Stop writing as soon as the limit is passed, instead of filling the disk first.
        written = 0
        try:
            with video_path.open("wb") as buffer:
                while chunk := file.file.read(1024 * 1024):
                    written += len(chunk)
                    if written > settings.MAX_VIDEO_SIZE:
                        break
                    buffer.write(chunk)
        except OSError as exc:
            video_path.unlink(missing_ok=True)
            raise HTTPException(status_code=500, detail="Failed to store video") from exc

        if written > settings.MAX_VIDEO_SIZE:
            video_path.unlink(missing_ok=True)
            raise too_large

        self._remove_uploaded_video(lesson)
        lesson.video_type = "upload"
        lesson.video_url = f"/uploads/videos/{video_name}"
        self.db.commit()
        self.db.refresh(lesson)
        return lesson

    async def summarize_lesson(self, lesson_id: int) -> Optional[Lesson]:
        """Generate an AI summary for a lesson's content and store it."""
        lesson = self.get_lesson(lesson_id)
        if not lesson:
            return None

        source = lesson.content or lesson.description or ""
        if not source or len(source.strip()) < 10:
            return lesson

        result = await ai_service.generate_summary(source, language="ar")
        summary = result.get("summary", "")
        key_points = result.get("key_points", [])
        if key_points:
            summary = summary + "\n\n### النقاط الرئيسية\n" + "\n".join(f"- {p}" for p in key_points)

        lesson.summary = summary.strip()
        self.db.commit()
        self.db.refresh(lesson)
        return lesson

    def get_course_analytics(self, course_id: int, instructor_id: Optional[int] = None) -> dict:
        course = self.get_course(course_id)
        if not course:
            raise HTTPException(status_code=404, detail="Course not found")
        if instructor_id is not None and course.instructor_id != instructor_id:
            raise HTTPException(status_code=403, detail="Only the course owner can view analytics")

        lessons = self.get_lessons_by_course(course_id)
        total_lessons = len(lessons)

        enrollments = self.db.query(Enrollment).filter(
            Enrollment.course_id == course_id,
        ).order_by(Enrollment.last_activity_at.desc()).all()

        students: List[dict] = []
        total_watch_time = 0
        total_completed_lessons = 0
        activity_dates: List = []
        for enrollment in enrollments:
            activity_dates.append(enrollment.last_activity_at)
            if enrollment.enrolled_at:
                activity_dates.append(enrollment.enrolled_at)
            if enrollment.completed_at:
                activity_dates.append(enrollment.completed_at)

            lesson_ids = [lesson.id for lesson in lessons]
            completed_count = 0
            watch_time = 0
            if lesson_ids:
                completed_count = self.db.query(LessonProgress).filter(
                    LessonProgress.enrollment_id == enrollment.id,
                    LessonProgress.lesson_id.in_(lesson_ids),
                    LessonProgress.completed.is_(True),
                ).count()
                watch_time = self.db.query(
                    func.coalesce(func.sum(LessonProgress.watch_time_seconds), 0)
                ).filter(LessonProgress.enrollment_id == enrollment.id).scalar() or 0

            total_completed_lessons += completed_count
            total_watch_time += watch_time

            student = enrollment.student
            students.append({
                "enrollment_id": enrollment.id,
                "student_id": enrollment.student_id,
                "username": student.username if student else "",
                "full_name": student.full_name if student else None,
                "email": student.email if student else None,
                "status": enrollment.status,
                "progress_percent": enrollment.progress_percent or 0,
                "completed_lessons": completed_count,
                "total_lessons": total_lessons,
                "total_watch_time_seconds": int(watch_time),
                "enrolled_at": enrollment.enrolled_at,
                "last_activity_at": enrollment.last_activity_at,
                "completed_at": enrollment.completed_at,
            })

        total_enrollments = len(enrollments)
        completed_enrollments = sum(1 for s in students if s["status"] == "completed")
        active_enrollments = sum(1 for s in students if s["status"] == "active")
        average_progress = (
            round(sum(s["progress_percent"] for s in students) / total_enrollments)
            if total_enrollments
            else 0
        )

        return {
            "course_id": course.id,
            "course_title": course.title,
            "total_lessons": total_lessons,
            "total_enrollments": total_enrollments,
            "active_enrollments": active_enrollments,
            "completed_enrollments": completed_enrollments,
            "average_progress": average_progress,
            "total_watch_time_seconds": int(total_watch_time),
            "total_completed_lessons": total_completed_lessons,
            "last_activity_at": max(activity_dates) if activity_dates else None,
            "students": students,
        }

    def get_teacher_overview(self, teacher_id: int) -> dict:
        """Aggregate analytics for every course owned by the teacher."""
        teacher = self.db.query(User).filter(User.id == teacher_id).first()
        courses = self.db.query(Course).filter(
            Course.instructor_id == teacher_id,
        ).order_by(Course.created_at.desc()).all()

        course_summaries: List[dict] = []
        total_lessons = 0
        total_enrollments = 0
        total_completed = 0
        total_watch_time = 0
        progress_values: List[int] = []
        activity_dates: List = []
        student_ids: set = set()

        for course in courses:
            analytics = self.get_course_analytics(course.id)
            total_lessons += analytics["total_lessons"]
            total_enrollments += analytics["total_enrollments"]
            total_completed += analytics["completed_enrollments"]
            total_watch_time += analytics["total_watch_time_seconds"]
            if analytics["total_enrollments"]:
                progress_values.append(analytics["average_progress"])
            if analytics["last_activity_at"]:
                activity_dates.append(analytics["last_activity_at"])
            for student in analytics["students"]:
                student_ids.add(student["student_id"])

            course_summaries.append({
                "course_id": course.id,
                "course_title": course.title,
                "is_published": bool(course.is_published),
                "total_lessons": analytics["total_lessons"],
                "total_enrollments": analytics["total_enrollments"],
                "completed_enrollments": analytics["completed_enrollments"],
                "average_progress": analytics["average_progress"],
                "total_watch_time_seconds": analytics["total_watch_time_seconds"],
                "last_activity_at": analytics["last_activity_at"],
            })

        return {
            "teacher_id": teacher.id if teacher else teacher_id,
            "teacher_name": (
                (teacher.full_name or teacher.username) if teacher else "معلم"
            ),
            "total_courses": len(courses),
            "published_courses": sum(1 for c in courses if c.is_published),
            "total_lessons": total_lessons,
            "total_students": len(student_ids),
            "total_enrollments": total_enrollments,
            "completed_enrollments": total_completed,
            "average_progress": (
                round(sum(progress_values) / len(progress_values)) if progress_values else 0
            ),
            "total_watch_time_seconds": total_watch_time,
            "last_activity_at": max(activity_dates) if activity_dates else None,
            "courses": course_summaries,
        }
