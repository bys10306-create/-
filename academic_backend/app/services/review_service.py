"""Course and instructor reviews, verified by enrollment."""
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.course import Course, Enrollment
from app.models.review import CourseReview, InstructorReview, ReviewStatus
from app.models.user import User
from app.schemas.review import ReviewCreate, ReviewUpdate


def _review_payload(review, *, course_id: Optional[int] = None, teacher_id: Optional[int] = None) -> dict:
    user = review.user
    return {
        "id": review.id,
        "course_id": course_id,
        "teacher_id": teacher_id,
        "user_id": review.user_id,
        "username": user.username if user else None,
        "full_name": user.full_name if user else None,
        "rating": review.rating,
        "comment": review.comment,
        "status": review.status,
        "hide_reason": review.hide_reason,
        "created_at": review.created_at,
        "updated_at": review.updated_at,
    }


class ReviewService:
    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------ aggregates
    def _course_stats(self, course_id: int) -> tuple:
        count, average = (
            self.db.query(func.count(CourseReview.id), func.avg(CourseReview.rating))
            .filter(
                CourseReview.course_id == course_id,
                CourseReview.status == ReviewStatus.VISIBLE,
            )
            .one()
        )
        return int(count or 0), round(float(average or 0), 2)

    def recompute_course(self, course: Course) -> Course:
        count, average = self._course_stats(course.id)
        course.ratings_count = count
        course.average_rating = average
        self.db.commit()
        self.db.refresh(course)
        return course

    def _instructor_stats(self, teacher_id: int) -> tuple:
        count, average = (
            self.db.query(func.count(InstructorReview.id), func.avg(InstructorReview.rating))
            .filter(
                InstructorReview.teacher_id == teacher_id,
                InstructorReview.status == ReviewStatus.VISIBLE,
            )
            .one()
        )
        return int(count or 0), round(float(average or 0), 2)

    # -------------------------------------------------------------- courses
    def _course_enrollment(self, course_id: int, user_id: int) -> Optional[Enrollment]:
        return self.db.query(Enrollment).filter(
            Enrollment.course_id == course_id,
            Enrollment.student_id == user_id,
        ).first()

    def upsert_course_review(self, user: User, course: Optional[Course], data: ReviewCreate) -> CourseReview:
        if course is None:
            raise HTTPException(status_code=404, detail="Course not found")
        if course.instructor_id == user.id:
            raise HTTPException(status_code=400, detail="لا يمكنك تقييم دورتك")
        enrollment = self._course_enrollment(course.id, user.id)
        if enrollment is None or enrollment.status in {"revoked", "canceled"}:
            raise HTTPException(status_code=403, detail="سجّل في الدورة قبل تقييمها")

        review = self.db.query(CourseReview).filter(
            CourseReview.course_id == course.id,
            CourseReview.user_id == user.id,
        ).first()
        if review is None:
            review = CourseReview(
                course_id=course.id,
                user_id=user.id,
                enrollment_id=enrollment.id,
                rating=data.rating,
                comment=data.comment,
                status=ReviewStatus.VISIBLE,
            )
            self.db.add(review)
        else:
            # An edited hidden review stays hidden until an admin re-checks it.
            review.rating = data.rating
            review.comment = data.comment
        self.db.commit()
        self.db.refresh(review)
        self.recompute_course(course)
        return review

    def list_course_reviews(self, course_id: int, skip: int = 0, limit: int = 20) -> dict:
        query = self.db.query(CourseReview).filter(
            CourseReview.course_id == course_id,
            CourseReview.status == ReviewStatus.VISIBLE,
        )
        total = query.count()
        rows = query.order_by(CourseReview.id.desc()).offset(skip).limit(limit).all()
        count, average = self._course_stats(course_id)
        return {
            "items": [_review_payload(row, course_id=course_id) for row in rows],
            "average_rating": average,
            "ratings_count": count,
            "total": total,
        }

    def get_course_review(self, review_id: int) -> Optional[CourseReview]:
        return self.db.query(CourseReview).filter(CourseReview.id == review_id).first()

    def update_course_review(self, user: User, review: CourseReview, data: ReviewUpdate) -> CourseReview:
        if review.user_id != user.id:
            raise HTTPException(status_code=403, detail="ليس تقييمك")
        if data.rating is not None:
            review.rating = data.rating
        if data.comment is not None:
            review.comment = data.comment
        self.db.commit()
        self.db.refresh(review)
        course = self.db.query(Course).filter(Course.id == review.course_id).first()
        if course is not None:
            self.recompute_course(course)
        return review

    def delete_course_review(self, user: User, review: CourseReview) -> None:
        is_admin = getattr(user.role, "value", user.role) == "admin"
        if review.user_id != user.id and not is_admin:
            raise HTTPException(status_code=403, detail="ليس تقييمك")
        course_id = review.course_id
        self.db.delete(review)
        self.db.commit()
        course = self.db.query(Course).filter(Course.id == course_id).first()
        if course is not None:
            self.recompute_course(course)

    # ----------------------------------------------------------- instructors
    def upsert_instructor_review(self, user: User, teacher: Optional[User], data: ReviewCreate) -> InstructorReview:
        if teacher is None:
            raise HTTPException(status_code=404, detail="Teacher not found")
        if teacher.id == user.id:
            raise HTTPException(status_code=400, detail="لا يمكنك تقييم نفسك")
        studied = (
            self.db.query(Enrollment.id)
            .join(Course, Course.id == Enrollment.course_id)
            .filter(
                Enrollment.student_id == user.id,
                Course.instructor_id == teacher.id,
            )
            .first()
        )
        if studied is None:
            raise HTTPException(status_code=403, detail="لا يمكنك تقييم أستاذ لم تدرس له")

        review = self.db.query(InstructorReview).filter(
            InstructorReview.teacher_id == teacher.id,
            InstructorReview.user_id == user.id,
        ).first()
        if review is None:
            review = InstructorReview(
                teacher_id=teacher.id,
                user_id=user.id,
                rating=data.rating,
                comment=data.comment,
                status=ReviewStatus.VISIBLE,
            )
            self.db.add(review)
        else:
            review.rating = data.rating
            review.comment = data.comment
        self.db.commit()
        self.db.refresh(review)
        return review

    def list_instructor_reviews(self, teacher_id: int, skip: int = 0, limit: int = 20) -> dict:
        query = self.db.query(InstructorReview).filter(
            InstructorReview.teacher_id == teacher_id,
            InstructorReview.status == ReviewStatus.VISIBLE,
        )
        rows = query.order_by(InstructorReview.id.desc()).offset(skip).limit(limit).all()
        count, average = self._instructor_stats(teacher_id)
        return {
            "items": [_review_payload(row, teacher_id=teacher_id) for row in rows],
            "average_rating": average,
            "ratings_count": count,
            "total": query.count(),
        }

    def teacher_profile(self, teacher: Optional[User]) -> dict:
        if teacher is None:
            raise HTTPException(status_code=404, detail="Teacher not found")
        count, average = self._instructor_stats(teacher.id)
        published = self.db.query(func.count(Course.id)).filter(
            Course.instructor_id == teacher.id,
            Course.is_published.is_(True),
        ).scalar() or 0
        return {
            "teacher_id": teacher.id,
            "teacher_name": teacher.full_name or teacher.username,
            "average_rating": average,
            "ratings_count": count,
            "published_courses": int(published),
        }

    # ---------------------------------------------------------------- admin
    def list_for_admin(self, status: Optional[str] = None, limit: int = 200) -> List[dict]:
        payloads: List[dict] = []
        course_query = self.db.query(CourseReview)
        instructor_query = self.db.query(InstructorReview)
        if status:
            course_query = course_query.filter(CourseReview.status == status)
            instructor_query = instructor_query.filter(InstructorReview.status == status)
        for row in course_query.order_by(CourseReview.id.desc()).limit(limit).all():
            payloads.append(_review_payload(row, course_id=row.course_id))
        for row in instructor_query.order_by(InstructorReview.id.desc()).limit(limit).all():
            payloads.append(_review_payload(row, teacher_id=row.teacher_id))
        payloads.sort(key=lambda item: item["id"], reverse=True)
        return payloads[:limit]

    def _get_any_review(self, target: str, review_id: int):
        if target == "course":
            return self.get_course_review(review_id)
        return self.db.query(InstructorReview).filter(InstructorReview.id == review_id).first()

    def set_hidden(self, target: str, review_id: int, hidden: bool, reason: Optional[str] = None):
        review = self._get_any_review(target, review_id)
        if review is None:
            raise HTTPException(status_code=404, detail="Review not found")
        review.status = ReviewStatus.HIDDEN if hidden else ReviewStatus.VISIBLE
        review.hide_reason = reason if hidden else None
        self.db.commit()
        self.db.refresh(review)
        if target == "course":
            course = self.db.query(Course).filter(Course.id == review.course_id).first()
            if course is not None:
                self.recompute_course(course)
            return _review_payload(review, course_id=review.course_id)
        return _review_payload(review, teacher_id=review.teacher_id)
