"""Celery task that processes an uploaded exam paper.

The task owns its own database session and runs the async service call in a
fresh event loop, so it works identically from a worker process or from an
eager (in-process) run.
"""
import asyncio
import logging

from app.core.celery_app import get_celery_app
from app.core.config import settings
from app.core.database import SessionLocal
from app.schemas.exam_paper import ProcessingRequest
from app.services.exam_paper_service import ExamPaperService

logger = logging.getLogger(__name__)


def process_paper_sync(paper_id: int, content_types: list) -> str:
    """Blocking entry point shared by the Celery task and eager mode."""
    db = SessionLocal()
    try:
        service = ExamPaperService(db)
        request = ProcessingRequest(paper_id=paper_id, content_types=list(content_types))
        asyncio.run(service.process_paper(paper_id, request))
    except Exception:
        # process_paper records the failure on the paper itself; this log covers
        # task-level failures such as a missing paper.
        logger.exception("Paper processing job failed: paper_id=%s", paper_id)
        raise
    finally:
        db.close()
    return f"paper:{paper_id}"


def _is_retryable(error: BaseException) -> bool:
    """Decide whether another attempt can possibly succeed.

    `AIServiceError` carries the classification (connection failures and 5xx
    are transient, 401/404 are not). `process_paper` wraps that error in an
    HTTPException, so the cause chain is inspected as well. Anything without a
    verdict (a database hiccup, a missing file) keeps the previous behaviour of
    being retried.
    """
    for candidate in (error, getattr(error, "__cause__", None), getattr(error, "__context__", None)):
        retryable = getattr(candidate, "retryable", None)
        if retryable is not None:
            return bool(retryable)
    return True


def _build_task():
    """Create the Celery task, or a no-op stand-in when Celery is disabled.

    The stand-in keeps `paper_tasks` importable in tests and in deployments
    without a broker, so nothing needs to guard the import.
    """
    celery_app = get_celery_app()
    if celery_app is None:
        return None

    @celery_app.task(
        bind=True,
        name="papers.process",
        acks_late=True,
        max_retries=settings.CELERY_TASK_MAX_RETRIES,
    )
    def process_paper(self, paper_id: int, content_types: list) -> str:  # type: ignore[no-untyped-def]
        logger.info(
            "Processing paper %s as celery job %s", paper_id, getattr(self.request, "id", "eager")
        )
        try:
            return process_paper_sync(paper_id, content_types)
        except Exception as error:
            # A transient AI/DB failure is worth retrying; a bad paper or a
            # misconfigured provider is not.
            if not _is_retryable(error) or self.request.retries >= self.max_retries:
                raise
            logger.warning("Retrying paper %s after error: %s", paper_id, error)
            raise self.retry(exc=error, countdown=5 * (self.request.retries + 1))

    return process_paper


process_paper = _build_task()
