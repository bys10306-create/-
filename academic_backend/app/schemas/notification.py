from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class NotificationResponse(BaseModel):
    id: int
    type: str
    title: str
    body: Optional[str] = None
    link: Optional[str] = None
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True


class UnreadCountResponse(BaseModel):
    unread: int


class NotificationListResponse(BaseModel):
    """Notifications plus the unread count, so the bell needs one request."""

    notifications: List[NotificationResponse] = []
    unread: int
