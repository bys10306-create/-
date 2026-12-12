"""In-app notifications.

Notifications are written by the services that already perform the meaningful
event (enrollment, lesson upload, review, subscription activation) and are
delivered to the web app on the next fetch. Nothing here raises: a failed
notification must never break the action that triggered it.
"""
import logging
from typing import List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.notification import Notification

logger = logging.getLogger(__name__)

# Notification kinds, used by the frontend for icon selection.
TYPE_COURSE_ENROLLED = "course.enrolled"
TYPE_LESSON_VIDEO = "lesson.video"
TYPE_COURSE_COMPLETED = "course.completed"
TYPE_PARENT_LINK = "parent.link"
TYPE_CONTENT_REVIEW = "content.review"
TYPE_SUBSCRIPTION = "subscription"
TYPE_MARKETPLACE = "marketplace"
TYPE_PAYOUT = "payout"
TYPE_SYSTEM = "system"


class NotificationService:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        user_id: int,
        type: str,
        title: str,
        body: Optional[str] = None,
        link: Optional[str] = None,
        commit: bool = True,
    ) -> Optional[Notification]:
        """Store one notification. Returns `None` if it could not be stored."""
        if not user_id:
            return None
        try:
            notification = Notification(
                user_id=user_id,
                type=type,
                title=title[:255],
                body=body,
                link=link,
                is_read=False,
            )
            self.db.add(notification)
            if commit:
                self.db.commit()
                self.db.refresh(notification)
            else:
                self.db.flush()
            return notification
        except Exception:
            # Callers are on a business code path; a notification is never
            # important enough to fail the request.
            logger.exception("Failed to create notification for user %s", user_id)
            try:
                self.db.rollback()
            except Exception:  # pragma: no cover - rollback of a dead session
                logger.exception("Rollback after notification failure failed")
            return None

    def create_many(self, user_ids: List[int], **kwargs) -> int:
        """Notify several users at once (e.g. every enrolled student)."""
        created = 0
        for user_id in dict.fromkeys(user_ids):  # de-duplicate, keep order
            if self.create(user_id, **kwargs) is not None:
                created += 1
        return created

    # ------------------------------------------------------------------ reads
    def list_for_user(
        self,
        user_id: int,
        limit: int = 50,
        unread_only: bool = False,
    ) -> List[Notification]:
        query = self.db.query(Notification).filter(Notification.user_id == user_id)
        if unread_only:
            query = query.filter(Notification.is_read.is_(False))
        return query.order_by(Notification.id.desc()).limit(limit).all()

    def unread_count(self, user_id: int) -> int:
        return (
            self.db.query(func.count(Notification.id))
            .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
            .scalar()
            or 0
        )

    def get(self, notification_id: int, user_id: int) -> Optional[Notification]:
        return (
            self.db.query(Notification)
            .filter(Notification.id == notification_id, Notification.user_id == user_id)
            .first()
        )

    # ----------------------------------------------------------------- writes
    def mark_read(self, notification_id: int, user_id: int) -> Optional[Notification]:
        notification = self.get(notification_id, user_id)
        if notification is None:
            return None
        notification.is_read = True
        self.db.commit()
        self.db.refresh(notification)
        return notification

    def mark_all_read(self, user_id: int) -> int:
        updated = (
            self.db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
            .update({Notification.is_read: True}, synchronize_session=False)
        )
        self.db.commit()
        return updated

    def delete(self, notification_id: int, user_id: int) -> bool:
        notification = self.get(notification_id, user_id)
        if notification is None:
            return False
        self.db.delete(notification)
        self.db.commit()
        return True
