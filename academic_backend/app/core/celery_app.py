"""Celery application factory.

The broker is optional on purpose: with no `CELERY_BROKER_URL` the app returns
`None` and the API keeps its in-process asyncio fallback, so local development
and tests never require a running Redis.
"""
import logging
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

_celery_app: Optional[object] = None
_unavailable_reason: Optional[str] = None


def celery_available() -> bool:
    """True when a broker is configured and the celery package is importable."""
    if not settings.CELERY_BROKER_URL.strip():
        return False
    return _import_error() is None


def _import_error() -> Optional[str]:
    try:
        import celery  # noqa: F401
    except ImportError as error:
        return f"celery is not installed ({error})"
    return None


def get_celery_app():
    """Return the shared Celery app, or `None` when Celery cannot be used."""
    global _celery_app, _unavailable_reason

    if _celery_app is not None:
        return _celery_app
    if _unavailable_reason is not None:
        return None
    if not settings.CELERY_BROKER_URL.strip():
        _unavailable_reason = "CELERY_BROKER_URL is not set"
        return None

    import_error = _import_error()
    if import_error:
        _unavailable_reason = import_error
        logger.warning("Celery disabled: %s", import_error)
        return None

    from celery import Celery

    backend = settings.CELERY_RESULT_BACKEND.strip() or settings.CELERY_BROKER_URL
    app = Celery(
        "academic_platform",
        broker=settings.CELERY_BROKER_URL,
        backend=backend,
        include=["app.tasks.paper_tasks"],
    )
    app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        result_expires=settings.CELERY_RESULT_EXPIRES,
        task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
        task_eager_propagates=settings.CELERY_TASK_ALWAYS_EAGER,
        broker_connection_retry_on_startup=True,
    )
    _celery_app = app
    return _celery_app


def celery_status() -> dict:
    """Diagnostic payload for the health endpoint."""
    reason = _unavailable_reason
    if not settings.CELERY_BROKER_URL.strip():
        reason = reason or "CELERY_BROKER_URL is not set"
    return {
        "available": celery_available(),
        "broker_configured": bool(settings.CELERY_BROKER_URL.strip()),
        "reason": None if celery_available() else reason,
    }


# Module-level instance so `celery -A app.core.celery_app worker` works.
app = get_celery_app()
