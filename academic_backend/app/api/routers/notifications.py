from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routers.auth import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.notification import (
    NotificationListResponse,
    NotificationResponse,
    UnreadCountResponse,
)
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def _require_auth(current_user: Optional[User]) -> User:
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    limit: int = Query(50, ge=1, le=200),
    unread_only: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Newest notifications for the signed-in user with the unread count."""
    user = _require_auth(current_user)
    service = NotificationService(db)
    items = service.list_for_user(user.id, limit=limit, unread_only=unread_only)
    return NotificationListResponse(
        notifications=[NotificationResponse.model_validate(item) for item in items],
        unread=service.unread_count(user.id),
    )


@router.get("/unread-count", response_model=UnreadCountResponse)
async def get_unread_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Unread badge count for the header bell."""
    user = _require_auth(current_user)
    return UnreadCountResponse(unread=NotificationService(db).unread_count(user.id))


@router.post("/{notification_id}/read", response_model=NotificationResponse)
async def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Mark one notification as read. Other users' notifications are hidden."""
    user = _require_auth(current_user)
    service = NotificationService(db)
    notification = service.mark_read(notification_id, user.id)
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    return NotificationResponse.model_validate(notification)


@router.post("/read-all", response_model=UnreadCountResponse)
async def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Mark every notification of the current user as read."""
    user = _require_auth(current_user)
    service = NotificationService(db)
    service.mark_all_read(user.id)
    # The payload carries the remaining unread count, not the number of rows
    # that were updated, so the bell badge can be refreshed from the response.
    return UnreadCountResponse(unread=service.unread_count(user.id))


@router.delete("/{notification_id}")
async def delete_notification(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete one of the current user's notifications."""
    user = _require_auth(current_user)
    if not NotificationService(db).delete(notification_id, user.id):
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"message": "Notification deleted"}
