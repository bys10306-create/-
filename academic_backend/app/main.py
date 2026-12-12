from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
import logging
import os

from app.core.config import settings
from app.core.database import init_db, check_database_connection, SessionLocal
from app.api.routers import exam_papers, auth, courses, parents, billing, notifications, search, media, grading, chat, marketplace, codes, reviews
from app.services.processing_tasks import cancel_background_tasks, queue_info
from app.services.ai_service import ai_service
from app.services.subscription_service import SubscriptionService

logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Academic Exam Papers Processing Platform API",
    docs_url="/docs" if not settings.IS_PRODUCTION else None,
    redoc_url="/redoc" if not settings.IS_PRODUCTION else None,
)

# Restrict Host headers when ALLOWED_HOSTS is configured (behind a reverse proxy).
if settings.ALLOWED_HOSTS:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create upload directory
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

# Lesson videos need HTTP Range (seeking, Safari/iOS); this route must precede the /uploads mount.
app.include_router(media.router)

# Mount static files for uploads
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# Include routers
app.include_router(auth.router, prefix=settings.API_V1_PREFIX, tags=["Auth"])
app.include_router(exam_papers.router, prefix=settings.API_V1_PREFIX)
app.include_router(courses.router, prefix=settings.API_V1_PREFIX)
app.include_router(parents.router, prefix=settings.API_V1_PREFIX)
app.include_router(billing.router, prefix=settings.API_V1_PREFIX)
app.include_router(marketplace.router, prefix=settings.API_V1_PREFIX)
app.include_router(codes.router, prefix=settings.API_V1_PREFIX)
app.include_router(reviews.router, prefix=settings.API_V1_PREFIX)
app.include_router(notifications.router, prefix=settings.API_V1_PREFIX)
app.include_router(search.router, prefix=settings.API_V1_PREFIX)
app.include_router(grading.router, prefix=settings.API_V1_PREFIX)
app.include_router(chat.router, prefix=settings.API_V1_PREFIX)

# Frontend built assets (dist folder). Production containers point
# FRONTEND_DIST_DIR at the assets copied into the image.
FRONTEND_DIST = settings.FRONTEND_DIST_DIR


@app.on_event("startup")
async def startup_event():
    logger.info(
        "Starting %s (environment=%s, database=%s)",
        settings.APP_NAME,
        settings.ENVIRONMENT,
        "sqlite" if settings.IS_SQLITE else "postgresql",
    )
    ai_status = ai_service.status()
    logger.info(
        "AI provider %s at %s (model=%s, timeout=%ss, retries=%s, simulated responses=%s)",
        ai_status["provider"],
        ai_status["url"],
        ai_status["model"],
        ai_status["timeout_seconds"],
        ai_status["max_retries"],
        ai_status["simulation_allowed"],
    )
    if not ai_status["simulation_allowed"]:
        logger.warning(
            "AI placeholder responses are disabled: a provider failure now fails the job"
        )
    if settings.RUN_MIGRATIONS_ON_STARTUP:
        init_db()
    else:
        logger.info("RUN_MIGRATIONS_ON_STARTUP is disabled; run `alembic upgrade head` manually")

    # Built-in subscription plans are inserted once and updated by code.
    session = SessionLocal()
    try:
        created = SubscriptionService(session).seed_plans()
        if created:
            logger.info("Seeded %s subscription plan(s)", created)
    except Exception:  # pragma: no cover - never block startup on seeding
        session.rollback()
        logger.exception("Failed to seed subscription plans")
    finally:
        session.close()


@app.on_event("shutdown")
async def shutdown_event():
    await cancel_background_tasks()


@app.get("/health")
async def health_check():
    """Liveness probe that also reports database connectivity."""
    database_ok = check_database_connection()
    payload = {
        "status": "healthy" if database_ok else "degraded",
        "environment": settings.ENVIRONMENT,
        "database": "ok" if database_ok else "unavailable",
        "queue": queue_info(),
        "ai": ai_service.status(),
    }
    if not database_ok:
        return JSONResponse(status_code=503, content=payload)
    return payload


_INDEX_HTML = os.path.join(FRONTEND_DIST, "index.html")

if os.path.isfile(_INDEX_HTML):
    # Only mount hashed assets when the build actually produced them, otherwise
    # a partial/empty dist folder would crash the app at import time.
    _ASSETS_DIR = os.path.join(FRONTEND_DIST, "assets")
    if os.path.isdir(_ASSETS_DIR):
        app.mount("/assets", StaticFiles(directory=_ASSETS_DIR), name="assets")

    @app.get("/", include_in_schema=False)
    async def serve_frontend():
        return FileResponse(_INDEX_HTML)

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        candidate = os.path.normpath(os.path.join(FRONTEND_DIST, full_path))
        if candidate.startswith(os.path.abspath(FRONTEND_DIST) + os.sep) and os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(_INDEX_HTML)
else:
    @app.get("/")
    async def root():
        return {
            "message": "Welcome to Academic Exam Papers Platform API",
            "version": "1.0.0",
            "docs": "/docs" if not settings.IS_PRODUCTION else None,
            "note": "Frontend not built. Run: cd academic_frontend && npm install && npm run build"
        }