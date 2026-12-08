"""Background job dispatch for exam paper processing.

Two queues are supported and chosen automatically:

* **celery** — used whenever `CELERY_BROKER_URL` is configured and the celery
  package is installed. Jobs survive a restart of the API process and can be
  scaled with extra workers.
* **asyncio** — the development fallback. Jobs run inside the API process on a
  shared event loop owned by one daemon thread, so they are lost if the process
  is restarted. This is reported through `queue_info()` so the health endpoint
  can surface it.

Both paths run exactly the same `ExamPaperService.process_paper` call with a
dedicated database session.
"""
import asyncio
import concurrent.futures
import logging
import threading
import time
from dataclasses import dataclass
from typing import Iterable, List, Optional

from app.core.celery_app import celery_status, get_celery_app
from app.core.database import SessionLocal
from app.schemas.exam_paper import ProcessingRequest
from app.services.exam_paper_service import ExamPaperService

logger = logging.getLogger(__name__)

# FastAPI runs synchronous endpoints in a worker thread, and a request-scoped
# loop is closed as soon as the response is sent, so in-process jobs get their
# own loop that lives in a single daemon thread.
_worker_loop: Optional[asyncio.AbstractEventLoop] = None
_worker_thread: Optional[threading.Thread] = None
_worker_lock = threading.Lock()
_worker_futures: set[concurrent.futures.Future] = set()


@dataclass
class JobHandle:
    """Where a job was sent, so the API can report it honestly."""

    queue: str
    job_id: Optional[str] = None

    def as_dict(self) -> dict:
        return {"queue": self.queue, "job_id": self.job_id}


async def _run_paper_processing(paper_id: int, content_types: Iterable[str]) -> None:
    """Run one paper job with its own database session."""
    db = SessionLocal()
    try:
        service = ExamPaperService(db)
        request = ProcessingRequest(
            paper_id=paper_id,
            content_types=list(content_types),
        )
        await service.process_paper(paper_id, request)
    except asyncio.CancelledError:
        logger.info("Paper processing task cancelled: paper_id=%s", paper_id)
        raise
    except Exception:
        # process_paper records the failure and changes the paper status. This
        # log is intentionally kept here for unexpected task-level failures.
        logger.exception("Unexpected paper processing failure: paper_id=%s", paper_id)
    finally:
        db.close()


def _enqueue_with_celery(paper_id: int, content_types: List[str]) -> Optional[JobHandle]:
    """Send the job to Celery; return `None` when the broker is unusable."""
    if get_celery_app() is None:
        return None

    try:
        from app.tasks.paper_tasks import process_paper

        if process_paper is None:
            return None
        result = process_paper.delay(paper_id, content_types)
    except Exception:
        # Never fail the request because the queue is down: fall back locally.
        logger.exception("Celery dispatch failed for paper_id=%s; using asyncio", paper_id)
        return None
    return JobHandle(queue="celery", job_id=getattr(result, "id", None))


def _worker_loop_main() -> None:
    """Body of the shared fallback loop thread."""
    global _worker_loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    _worker_loop = loop
    try:
        loop.run_forever()
    finally:
        loop.close()


def get_worker_loop() -> Optional[asyncio.AbstractEventLoop]:
    """Return the shared fallback loop, starting its thread on first use."""
    global _worker_thread
    with _worker_lock:
        if _worker_loop is not None and not _worker_loop.is_closed():
            return _worker_loop
        _worker_thread = threading.Thread(
            target=_worker_loop_main, name="paper-worker", daemon=True
        )
        _worker_thread.start()

    # The loop object is published by the thread, so wait for it briefly.
    deadline = time.monotonic() + 5.0
    while _worker_loop is None and time.monotonic() < deadline:
        time.sleep(0.01)
    return _worker_loop


def _dispatch_local(paper_id: int, types: List[str]) -> None:
    """Start the in-process job on the shared fallback loop.

    The loop that serves the request is deliberately not used: it is closed
    again as soon as the response is sent (which is what a test client does
    after every call), and a job attached to it would be dropped silently.
    """
    coroutine = _run_paper_processing(paper_id, types)
    worker_loop = get_worker_loop()
    if worker_loop is None:  # pragma: no cover - the thread always starts
        coroutine.close()
        logger.error("No event loop available to process paper %s", paper_id)
        return
    future = asyncio.run_coroutine_threadsafe(coroutine, worker_loop)
    _worker_futures.add(future)
    future.add_done_callback(_worker_futures.discard)


def schedule_paper_processing(paper_id: int, content_types: Iterable[str]) -> JobHandle:
    """Queue processing after the HTTP response has been returned."""
    types = list(content_types)

    handle = _enqueue_with_celery(paper_id, types)
    if handle is not None:
        logger.info("Paper %s queued on celery as job %s", paper_id, handle.job_id)
        return handle

    _dispatch_local(paper_id, types)
    return JobHandle(queue="asyncio")


def queue_info() -> dict:
    """Diagnostic payload describing the active job queue."""
    status = celery_status()
    return {
        "queue": "celery" if status["available"] else "asyncio",
        "celery": status,
        # Queued work only survives a restart on a real broker.
        "durable": bool(status["available"]),
        "fallback_loop": "shared-thread" if _worker_loop is not None else "not-started",
    }


async def cancel_background_tasks() -> None:
    """Cancel in-flight in-process jobs during graceful application shutdown.

    Celery jobs are untouched: the worker owns their lifecycle and will finish
    or retry them on its own.
    """
    for future in list(_worker_futures):
        future.cancel()
