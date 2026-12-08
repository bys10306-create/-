from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import Session

from app.api.routers.auth import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.parent import (
    ChildReport,
    ParentLinkCreate,
    ParentOverview,
    ParentStudentLinkResponse,
)
from app.services.parent_service import ParentService
from app.services.notification_service import NotificationService, TYPE_PARENT_LINK

router = APIRouter(prefix="/parents", tags=["Parents"])


def _require_parent(current_user: User | None) -> User:
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if current_user.role not in {"parent", "admin"}:
        raise HTTPException(status_code=403, detail="Parent account required")
    return current_user


@router.post("/links", response_model=ParentStudentLinkResponse, status_code=201)
async def request_student_link(
    data: ParentLinkCreate,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a pending parent-to-student link request."""
    parent = _require_parent(current_user)
    service = ParentService(db)
    link = service.create_request(parent.id, data.student_id, data.relationship)

    student = db.query(User).filter(User.id == data.student_id).first()
    if student is not None and parent.role != "admin":
        parent_name = parent.full_name or parent.username
        NotificationService(db).create(
            user_id=student.id,
            type=TYPE_PARENT_LINK,
            title="طلب ارتباط من ولي أمر",
            body=f"{parent_name} يطلب متابعة تقدّمك. يمكنك القبول أو الرفض من صفحة ولي الأمر.",
            link="/parent",
        )
    return link


@router.get("/children", response_model=List[ParentStudentLinkResponse])
async def list_my_children(
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List active children linked to the current parent."""
    parent = _require_parent(current_user)
    return ParentService(db).list_children(parent.id)


@router.get("/requests", response_model=List[ParentStudentLinkResponse])
async def list_parent_requests(
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List parent link requests addressed to the current student."""
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if current_user.role not in {"student", "admin"}:
        raise HTTPException(status_code=403, detail="Student account required")
    return ParentService(db).list_requests(current_user.id)


@router.post("/links/{link_id}/accept", response_model=ParentStudentLinkResponse)
async def accept_parent_link(
    link_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    service = ParentService(db)
    link = service.get_link(link_id)
    accepted = service.accept_request(link_id, current_user.id)

    if link is not None and link.parent_id and current_user.role != "admin":
        student = db.query(User).filter(User.id == current_user.id).first()
        student_name = (student.full_name or student.username) if student else "الطالب"
        NotificationService(db).create(
            user_id=link.parent_id,
            type=TYPE_PARENT_LINK,
            title="تم قبول طلب المتابعة",
            body=f"وافق {student_name} على ربط حسابك لحساب ولي الأمر.",
            link="/parent",
        )
    return accepted


@router.post("/links/{link_id}/reject", response_model=ParentStudentLinkResponse)
async def reject_parent_link(
    link_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return ParentService(db).reject_request(link_id, current_user.id)


@router.get("/overview", response_model=ParentOverview)
async def parent_overview(
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Aggregated progress of every child linked to the current parent."""
    parent = _require_parent(current_user)
    return ParentService(db).get_overview(parent.id)


@router.get("/children/{student_id}/report", response_model=ChildReport)
async def child_report(
    student_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Detailed progress report of one child (active link required)."""
    parent = _require_parent(current_user)
    return ParentService(db).get_child_report(parent.id, student_id)


@router.get("/children/{student_id}/report.csv")
async def child_report_csv(
    student_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download the child report as an Excel-friendly CSV file."""
    parent = _require_parent(current_user)
    service = ParentService(db)
    report = service.get_child_report(parent.id, student_id)
    return Response(
        content=service.build_csv(report),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="student-{student_id}-report.csv"'
        },
    )


@router.get("/children/{student_id}/report/print", response_class=HTMLResponse)
async def child_report_print(
    student_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Printable RTL page; the browser can save it as PDF."""
    parent = _require_parent(current_user)
    service = ParentService(db)
    report = service.get_child_report(parent.id, student_id)
    return HTMLResponse(content=service.build_printable_html(report))
