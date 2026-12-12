"""Course and instructor review endpoints."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routers.auth import get_current_user
from app.core.database import get_db
from app.models.course import Course
from app.models.user import User
from app.schemas.review import (
    HideReviewRequest,
    ReviewCreate,
    ReviewListResponse,
    ReviewResponse,
    ReviewUpdate,
    TeacherProfileResponse,
)
from app.services.review_service import ReviewService

router = APIRouter(tags=["Reviews"])


def _require_auth(current_user: Optional[User]) -> User:
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user


def _require_admin(current_user: Optional[User]) -> User:
    user = _require_auth(current_user)
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


# ------------------------------------------------------------------ courses
@router.get("/courses/{course_id}/reviews", response_model=ReviewListResponse)
async def list_course_reviews(
    course_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return ReviewListResponse(**ReviewService(db).list_course_reviews(course_id, skip=skip, limit=limit))


@router.post("/courses/{course_id}/reviews", response_model=ReviewResponse)
async def create_course_review(
    course_id: int,
    data: ReviewCreate,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Only enrolled students can review; a second call updates the review."""
    user = _require_auth(current_user)
    course = db.query(Course).filter(Course.id == course_id).first()
    review = ReviewService(db).upsert_course_review(user, course, data)
    return ReviewResponse(**{
        "id": review.id,
        "course_id": review.course_id,
        "user_id": review.user_id,
        "username": user.username,
        "full_name": user.full_name,
        "rating": review.rating,
        "comment": review.comment,
        "status": review.status,
        "hide_reason": review.hide_reason,
        "created_at": review.created_at,
        "updated_at": review.updated_at,
    })


@router.patch("/reviews/{review_id}", response_model=ReviewResponse)
async def update_review(
    review_id: int,
    data: ReviewUpdate,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = _require_auth(current_user)
    service = ReviewService(db)
    review = service.get_course_review(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    review = service.update_course_review(user, review, data)
    return ReviewResponse.model_validate(review)


@router.delete("/reviews/{review_id}")
async def delete_review(
    review_id: int,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = _require_auth(current_user)
    service = ReviewService(db)
    review = service.get_course_review(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    service.delete_course_review(user, review)
    return {"message": "Review deleted"}


# --------------------------------------------------------------- instructors
@router.get("/teachers/{teacher_id}", response_model=TeacherProfileResponse)
async def get_teacher_profile(teacher_id: int, db: Session = Depends(get_db)):
    teacher = db.query(User).filter(User.id == teacher_id).first()
    return TeacherProfileResponse(**ReviewService(db).teacher_profile(teacher))


@router.get("/teachers/{teacher_id}/reviews", response_model=ReviewListResponse)
async def list_instructor_reviews(
    teacher_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return ReviewListResponse(**ReviewService(db).list_instructor_reviews(teacher_id, skip=skip, limit=limit))


@router.post("/teachers/{teacher_id}/reviews", response_model=ReviewResponse)
async def create_instructor_review(
    teacher_id: int,
    data: ReviewCreate,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = _require_auth(current_user)
    teacher = db.query(User).filter(User.id == teacher_id).first()
    review = ReviewService(db).upsert_instructor_review(user, teacher, data)
    return ReviewResponse(**{
        "id": review.id,
        "teacher_id": teacher_id,
        "user_id": review.user_id,
        "username": user.username,
        "full_name": user.full_name,
        "rating": review.rating,
        "comment": review.comment,
        "status": review.status,
        "hide_reason": review.hide_reason,
        "created_at": review.created_at,
        "updated_at": review.updated_at,
    })


# -------------------------------------------------------------------- admin
@router.get("/admin/reviews", response_model=list)
async def admin_list_reviews(
    status: Optional[str] = None,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(current_user)
    return ReviewService(db).list_for_admin(status=status)


@router.post("/admin/reviews/{target}/{review_id}/hide", response_model=ReviewResponse)
async def admin_hide_review(
    target: str,
    review_id: int,
    data: HideReviewRequest,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(current_user)
    if target not in {"course", "teacher"}:
        raise HTTPException(status_code=400, detail="target must be 'course' or 'teacher'")
    return ReviewResponse(**ReviewService(db).set_hidden(target, review_id, True, data.reason))


@router.post("/admin/reviews/{target}/{review_id}/unhide", response_model=ReviewResponse)
async def admin_unhide_review(
    target: str,
    review_id: int,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(current_user)
    if target not in {"course", "teacher"}:
        raise HTTPException(status_code=400, detail="target must be 'course' or 'teacher'")
    return ReviewResponse(**ReviewService(db).set_hidden(target, review_id, False))
