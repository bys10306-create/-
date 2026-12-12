from typing import List
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.course_service import CourseService
from app.services.marketplace_service import MarketplaceService
from app.services.subscription_service import SubscriptionService
from app.services.notification_service import (
    NotificationService,
    TYPE_COURSE_COMPLETED,
    TYPE_COURSE_ENROLLED,
    TYPE_LESSON_VIDEO,
)
from app.schemas.course import (
    CourseCreate, CourseUpdate, CourseResponse,
    LessonBase, LessonCreate, LessonUpdate, LessonResponse,
    EnrollmentResponse, LessonProgressResponse, ProgressUpdate,
    CourseProgressReport, CourseAnalytics, TeacherOverview,
)
from app.schemas.billing import InvoiceResponse
from app.schemas.marketplace import CoursePurchaseResponse, PurchaseCheckoutResponse
from app.api.routers.auth import get_current_user
from app.models.user import User, ParentStudentLink


router = APIRouter(prefix="/courses", tags=["Courses"])


def _require_auth(current_user: User | None):
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user


def _ensure_owner_or_admin(course, current_user: User | None):
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    if course.instructor_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="You do not have permission to modify this course")
    return course


def _enrollment_response(service: CourseService, enrollment):
    lessons = service.get_lessons_by_course(enrollment.course_id)
    completed_lessons = sum(1 for item in enrollment.lesson_progress if item.completed)
    response = EnrollmentResponse.model_validate(enrollment)
    return response.model_copy(update={
        "completed_lessons": completed_lessons,
        "total_lessons": len(lessons),
    })


@router.post("", response_model=CourseResponse)
async def create_course(
    data: CourseCreate,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new course (authenticated users only)"""
    user = _require_auth(current_user)
    if user.role not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Only teachers and admins can create courses")
    # Plan limit: number of courses the teacher may publish.
    SubscriptionService(db).enforce(user, "courses")
    service = CourseService(db)
    course = service.create_course(data, instructor_id=user.id)
    return CourseResponse.model_validate(course)


@router.get("", response_model=List[CourseResponse])
async def list_courses(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    mine_only: bool = Query(False),
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List courses. Published courses are public; set mine_only=true to see your own (incl. drafts)."""
    service = CourseService(db)
    include_unpublished = mine_only and current_user is not None
    courses = service.get_courses(skip=skip, limit=limit, include_unpublished=include_unpublished)
    if mine_only and current_user is not None:
        courses = [c for c in courses if c.instructor_id == current_user.id or current_user.role == "admin"]
    return [CourseResponse.model_validate(c) for c in courses]


@router.get("/{course_id}", response_model=CourseResponse)
async def get_course(course_id: int, db: Session = Depends(get_db)):
    """Get course by ID (with its lessons)"""
    service = CourseService(db)
    course = service.get_course(course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return CourseResponse.model_validate(course)


@router.patch("/{course_id}", response_model=CourseResponse)
async def update_course(
    course_id: int,
    data: CourseUpdate,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update course metadata (owner or admin)"""
    service = CourseService(db)
    course = service.get_course(course_id)
    _ensure_owner_or_admin(course, current_user)
    course = service.update_course(course_id, data)
    return CourseResponse.model_validate(course)


@router.delete("/{course_id}")
async def delete_course(
    course_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete course (owner or admin)"""
    service = CourseService(db)
    course = service.get_course(course_id)
    _ensure_owner_or_admin(course, current_user)
    success = service.delete_course(course_id)
    if not success:
        raise HTTPException(status_code=404, detail="Course not found")
    return {"message": "Course deleted successfully"}


# ---- Lessons ----
@router.post("/{course_id}/lessons", response_model=LessonResponse)
async def create_lesson(
    course_id: int,
    data: LessonBase,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add a lesson (with optional video) to a course (owner or admin)"""
    service = CourseService(db)
    course = service.get_course(course_id)
    _ensure_owner_or_admin(course, current_user)
    lesson = service.create_lesson(LessonCreate(**data.model_dump(), course_id=course_id))
    if not lesson:
        raise HTTPException(status_code=404, detail="Course not found")
    return LessonResponse.model_validate(lesson)


@router.post("/{course_id}/lessons/{lesson_id}/video", response_model=LessonResponse)
async def upload_lesson_video(
    course_id: int,
    lesson_id: int,
    file: UploadFile = File(...),
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload and attach a recorded lesson video (course owner or admin only)."""
    service = CourseService(db)
    course = _ensure_owner_or_admin(service.get_course(course_id), current_user)
    lesson = service.get_lesson(lesson_id)
    if not lesson or lesson.course_id != course_id:
        raise HTTPException(status_code=404, detail="Lesson not found")

    # Storage is billed to the course owner, never to an admin uploading on their behalf.
    billing = SubscriptionService(db)
    billable = current_user
    if course.instructor_id and course.instructor_id != current_user.id:
        owner = db.query(User).filter(User.id == course.instructor_id).first()
        if owner is not None:
            billable = owner
    billing.ensure_storage_available(billable, file.size or 0)
    # Bill the bytes actually stored, and give back the space of the video being replaced.
    old_path = service._video_path_from_url(lesson.video_url) if lesson.video_type == "upload" else None
    old_size = old_path.stat().st_size if old_path and old_path.is_file() else 0
    lesson = service.upload_lesson_video(lesson_id, file)
    new_path = service._video_path_from_url(lesson.video_url)
    new_size = new_path.stat().st_size if new_path and new_path.is_file() else (file.size or 0)
    billing.add_storage(billable.id, new_size - old_size)

    # Every enrolled student gets told that a new recording is waiting.
    NotificationService(db).create_many(
        [enrollment.student_id for enrollment in service.get_enrollments(course_id)],
        type=TYPE_LESSON_VIDEO,
        title="درس مسجّل جديد",
        body=f"أُضيف فيديو للدرس «{lesson.title}» في دورة «{course.title}».",
        link=f"/courses/{course_id}",
    )
    return LessonResponse.model_validate(lesson)


@router.get("/{course_id}/lessons", response_model=List[LessonResponse])
async def list_lessons(course_id: int, db: Session = Depends(get_db)):
    """List all lessons for a course"""
    service = CourseService(db)
    lessons = service.get_lessons_by_course(course_id)
    return [LessonResponse.model_validate(l) for l in lessons]


@router.post("/{course_id}/enroll", response_model=EnrollmentResponse)
async def enroll_in_course(
    course_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Enroll the current user in a course (paid courses require a purchase)."""
    user = _require_auth(current_user)
    service = CourseService(db)
    course = service.get_course(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")

    # Paid course: an active purchase is the access ticket. Owners and admins
    # are never charged (see MarketplaceService.has_access).
    if not MarketplaceService(db).has_access(course, user):
        raise HTTPException(
            status_code=402,
            detail="هذه الدورة مدفوعة. أكمل عملية الشراء أولاً ثم سجّل فيها.",
        )

    # Plan limit: how many courses a student may follow at the same time.
    # Owners and admins are never limited on a course they manage.
    already_enrolled = service.get_enrollment(course_id, user.id) is not None
    if not already_enrolled and course.instructor_id != user.id and user.role != "admin":
        SubscriptionService(db).enforce(user, "enrolled_courses")
    enrollment = service.enroll_student(course_id, user.id)

    if not already_enrolled:
        course = service.get_course(course_id)
        display_name = user.full_name or user.username
        if course is not None and course.instructor_id and course.instructor_id != user.id:
            NotificationService(db).create(
                user_id=course.instructor_id,
                type=TYPE_COURSE_ENROLLED,
                title="تسجيل طالب جديد في دورتك",
                body=f"انضم {display_name} إلى دورة «{course.title}».",
                link=f"/courses/{course_id}",
            )
    return _enrollment_response(service, enrollment)


@router.post("/{course_id}/purchase", response_model=PurchaseCheckoutResponse)
async def purchase_course(
    course_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Start (or resume) the payment of a priced course.

    Creates a pending invoice; the enrollment is created automatically once an
    admin confirms the transfer or the payment gateway webhook arrives.
    """
    user = _require_auth(current_user)
    course = CourseService(db).get_course(course_id)
    purchase, invoice, checkout = MarketplaceService(db).create_purchase(user, course)
    return PurchaseCheckoutResponse(
        purchase=CoursePurchaseResponse.model_validate(purchase),
        invoice=InvoiceResponse.model_validate(invoice),
        checkout_url=checkout.url,
        instructions=checkout.instructions,
    )


@router.get("/{course_id}/purchase", response_model=PurchaseCheckoutResponse)
async def get_course_purchase(
    course_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Status of the current user's purchase for a course."""
    user = _require_auth(current_user)
    course = CourseService(db).get_course(course_id)
    purchase, checkout = MarketplaceService(db).purchase_checkout(user, course)
    return PurchaseCheckoutResponse(
        purchase=CoursePurchaseResponse.model_validate(purchase),
        invoice=InvoiceResponse.model_validate(purchase.invoice),
        checkout_url=checkout.url,
        instructions=checkout.instructions,
    )


@router.get("/{course_id}/progress", response_model=EnrollmentResponse)
async def get_my_course_progress(
    course_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get the current user's enrollment and lesson progress."""
    user = _require_auth(current_user)
    service = CourseService(db)
    enrollment = service.get_enrollment(course_id, user.id)
    if not enrollment:
        raise HTTPException(status_code=404, detail="Enrollment not found")
    return _enrollment_response(service, enrollment)


@router.get("/{course_id}/report", response_model=CourseProgressReport)
async def get_course_progress_report(
    course_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a detailed progress report for the current user."""
    user = _require_auth(current_user)
    service = CourseService(db)
    return service.get_progress_report(course_id, user.id)


@router.get("/{course_id}/analytics", response_model=CourseAnalytics)
async def get_course_analytics(
    course_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Teacher analytics: per-student progress inside one owned course."""
    user = _require_auth(current_user)
    service = CourseService(db)
    course = service.get_course(course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    if user.role != "admin" and course.instructor_id != user.id:
        raise HTTPException(status_code=403, detail="Only the course owner can view analytics")
    return service.get_course_analytics(course_id)


@router.get("/analytics/overview", response_model=TeacherOverview)
async def get_teacher_overview(
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Aggregated analytics across every course owned by the teacher."""
    user = _require_auth(current_user)
    if user.role not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Teacher account required")
    return CourseService(db).get_teacher_overview(user.id)


@router.get("/{course_id}/enrollments", response_model=List[EnrollmentResponse])
async def list_course_enrollments(
    course_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List student progress for a course (owner or admin only)."""
    service = CourseService(db)
    course = service.get_course(course_id)
    _ensure_owner_or_admin(course, current_user)
    return [_enrollment_response(service, item) for item in service.get_enrollments(course_id)]


@router.post("/{course_id}/lessons/{lesson_id}/progress", response_model=LessonProgressResponse)
async def update_lesson_progress(
    course_id: int,
    lesson_id: int,
    data: ProgressUpdate,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create or update the current user's progress for a lesson."""
    user = _require_auth(current_user)
    service = CourseService(db)
    # Snapshot completion so a finishing student notifies the parents once.
    before = service.get_enrollment(course_id, user.id)
    was_completed = before is not None and before.completed_at is not None

    progress = service.update_lesson_progress(course_id, lesson_id, user.id, data)

    enrollment = service.get_enrollment(course_id, user.id)
    if enrollment is not None and not was_completed and enrollment.completed_at is not None:
        course = service.get_course(course_id)
        student_name = user.full_name or user.username
        course_title = course.title if course else f"الدورة #{course_id}"
        parent_ids = [
            link.parent_id
            for link in db.query(ParentStudentLink).filter(
                ParentStudentLink.student_id == user.id,
                ParentStudentLink.status == "active",
            ).all()
        ]
        NotificationService(db).create_many(
            parent_ids,
            type=TYPE_COURSE_COMPLETED,
            title="ابنكم أكمل دورة",
            body=f"أكمل {student_name} دورة «{course_title}» بنجاح.",
            link=f"/courses/{course_id}",
        )
    return LessonProgressResponse.model_validate(progress)


@router.get("/{course_id}/lessons/{lesson_id}/progress", response_model=LessonProgressResponse)
async def get_lesson_progress(
    course_id: int,
    lesson_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get the current user's progress for a lesson."""
    user = _require_auth(current_user)
    service = CourseService(db)
    progress = service.get_lesson_progress(course_id, lesson_id, user.id)
    return LessonProgressResponse.model_validate(progress)


@router.patch("/{course_id}/lessons/{lesson_id}", response_model=LessonResponse)
async def update_lesson(
    course_id: int,
    lesson_id: int,
    data: LessonUpdate,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a lesson (owner or admin)"""
    service = CourseService(db)
    course = service.get_course(course_id)
    _ensure_owner_or_admin(course, current_user)
    lesson = service.update_lesson(lesson_id, data)
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")
    return LessonResponse.model_validate(lesson)


@router.delete("/{course_id}/lessons/{lesson_id}")
async def delete_lesson(
    course_id: int,
    lesson_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a lesson (owner or admin)"""
    service = CourseService(db)
    course = service.get_course(course_id)
    _ensure_owner_or_admin(course, current_user)
    success = service.delete_lesson(lesson_id)
    if not success:
        raise HTTPException(status_code=404, detail="Lesson not found")
    return {"message": "Lesson deleted successfully"}


@router.post("/{course_id}/lessons/{lesson_id}/summarize", response_model=LessonResponse)
async def summarize_lesson_ai(
    course_id: int,
    lesson_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate an AI summary for a lesson's content (any authenticated user)"""
    _require_auth(current_user)
    service = CourseService(db)
    course = service.get_course(course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    lesson = service.get_lesson(lesson_id)
    if not lesson or lesson.course_id != course_id:
        raise HTTPException(status_code=404, detail="Lesson not found")

    lesson = await service.summarize_lesson(lesson_id)
    return LessonResponse.model_validate(lesson)
