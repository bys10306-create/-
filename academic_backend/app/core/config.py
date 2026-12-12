import os
from pathlib import Path
from typing import List, Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings


BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE_PATH = BACKEND_DIR / "academic.db"
DEFAULT_UPLOAD_DIR = BACKEND_DIR / "uploads"
DEFAULT_DATABASE_URL = f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"


def _stable_database_url(value: str) -> str:
    """Resolve relative SQLite paths against the backend directory.

    PostgreSQL URLs (`postgresql://`, `postgresql+psycopg2://`) are returned
    unchanged apart from converting the legacy `postgres://` scheme which
    SQLAlchemy 2.x no longer accepts.
    """
    if not value:
        return DEFAULT_DATABASE_URL
    if value in {"sqlite://", "sqlite:///:memory:"}:
        return value
    if value.startswith("postgres://"):
        # SQLAlchemy 2.x requires an explicit driver.
        return "postgresql://" + value[len("postgres://"):]
    if value.startswith("sqlite:///") and not value.startswith("sqlite:////"):
        raw_path = value[len("sqlite:///"):]
        path = Path(raw_path)
        if not path.is_absolute():
            path = BACKEND_DIR / path
        return f"sqlite:///{path.as_posix()}"
    return value


def _database_engine(value: str) -> str:
    """Normalize the SQLAlchemy driver used for PostgreSQL connections."""
    if value.startswith("postgresql+"):
        return value
    if value.startswith("postgresql://"):
        return value.replace("postgresql://", "postgresql+psycopg2://", 1)
    return value


def _csv_list(value) -> list:
    """Accept both JSON lists and comma separated environment values."""
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    if text.startswith("["):
        import json

        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        except (ValueError, TypeError):
            pass
    return [part.strip() for part in text.split(",") if part.strip()]


def _stable_upload_dir(value: str) -> str:
    """Resolve relative upload paths against the backend directory."""
    if not value:
        return str(DEFAULT_UPLOAD_DIR)
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = BACKEND_DIR / path
    return str(path)


class Settings(BaseSettings):
    APP_NAME: str = "Academic Exam Papers Platform"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"  # development | staging | production

    # File upload settings
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    MAX_VIDEO_SIZE: int = 500 * 1024 * 1024  # 500MB
    ALLOWED_EXTENSIONS: List[str] = [".pdf", ".doc", ".docx", ".txt", ".md"]
    # Only formats browsers play in <video>; .avi/.mkv uploads would be unplayable for students.
    ALLOWED_VIDEO_EXTENSIONS: List[str] = [".mp4", ".webm", ".mov", ".m4v"]
    UPLOAD_DIR: str = str(DEFAULT_UPLOAD_DIR)

    # Built frontend assets served by FastAPI (SPA). Set an absolute path in
    # production containers, e.g. /app/frontend_dist.
    FRONTEND_DIST_DIR: str = ""

    # Authentication settings
    # Must be independent from AI_SERVICE_API_KEY. In production it is required.
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # AI Service settings
    # Supported providers: llama_cpp (OpenAI-compatible) and generic (/generate).
    AI_SERVICE_PROVIDER: str = os.getenv("AI_SERVICE_PROVIDER", "llama_cpp")
    AI_SERVICE_URL: str = os.getenv("AI_SERVICE_URL", "http://127.0.0.1:8080")
    AI_SERVICE_API_KEY: str = os.getenv("AI_SERVICE_API_KEY", "")
    AI_SERVICE_MODEL: str = os.getenv("AI_SERVICE_MODEL", "qwen2.5")
    # Per-request timeout for provider calls (seconds).
    AI_SERVICE_TIMEOUT_SECONDS: int = 120
    # Extra attempts after a transient failure (connection error, timeout, 429, 5xx).
    # Permanent failures (401/404, malformed payload) are never retried.
    AI_MAX_RETRIES: int = 2
    # Linear backoff between attempts: attempt N waits N * this value.
    AI_RETRY_BACKOFF_SECONDS: float = 1.0
    # Placeholder text is returned when the provider is unreachable so the flow
    # stays demoable without a model. `None` derives it from ENVIRONMENT, which
    # always disables it in production. Set explicitly to override.
    AI_ALLOW_SIMULATED_RESPONSE: Optional[bool] = None

    # Handwritten grading service (grader_service/). Empty GRADER_URL disables the feature.
    # These keys stay on the server: the browser never talks to the grader directly.
    GRADER_URL: str = os.getenv("GRADER_URL", "")
    GRADER_API_KEY: str = os.getenv("GRADER_API_KEY", "")
    # Must equal WEBHOOK_SECRET in grader_service/.env.
    GRADER_WEBHOOK_SECRET: str = os.getenv("GRADER_WEBHOOK_SECRET", "")
    # Public URL of POST /api/v1/grading/webhook as the grader can reach it. Empty = no
    # webhook; results are then fetched by polling when the teacher opens the list.
    GRADER_CALLBACK_URL: str = os.getenv("GRADER_CALLBACK_URL", "")
    GRADER_TIMEOUT_SECONDS: float = 30.0
    # Seconds between polls of one pending submission (webhook fallback).
    GRADER_POLL_INTERVAL_SECONDS: int = 10
    GRADER_MAX_PAGES: int = 6
    GRADER_MAX_IMAGE_MB: int = 12

    # Database
    DATABASE_URL: str = DEFAULT_DATABASE_URL
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_RECYCLE: int = 1800  # seconds; recycles stale connections
    DB_POOL_TIMEOUT: int = 30
    DB_CONNECT_TIMEOUT: int = 10
    # When false, migrations must be applied manually (`alembic upgrade head`).
    # Recommended with multiple workers to avoid concurrent migrations.
    RUN_MIGRATIONS_ON_STARTUP: bool = True

    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]
    # Optional reverse-proxy host allow list (empty = accept any host).
    ALLOWED_HOSTS: List[str] = []

    # Background jobs (Celery + Redis). When no broker is configured the app
    # keeps using in-process asyncio tasks, which is fine for development but
    # loses queued work on restart.
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", "")
    CELERY_RESULT_BACKEND: str = os.getenv("CELERY_RESULT_BACKEND", "")
    CELERY_TASK_ALWAYS_EAGER: bool = False
    CELERY_RESULT_EXPIRES: int = 3600
    # Retries for a failed job before it is marked as permanently failed.
    CELERY_TASK_MAX_RETRIES: int = 2

    # Billing / subscriptions
    BILLING_CURRENCY: str = "IQD"
    # manual = invoice confirmed by an admin; a gateway adapter can be added.
    PAYMENT_PROVIDER: str = "manual"
    # Shared secret for HMAC-SHA256 signature verification of gateway callbacks.
    BILLING_WEBHOOK_SECRET: str = os.getenv("BILLING_WEBHOOK_SECRET", "")
    # Replay protection: reject signatures older than this many seconds.
    BILLING_WEBHOOK_TOLERANCE_SECONDS: int = 300
    # Shown to the user on the invoice screen for manual payment.
    BILLING_PAYMENT_INSTRUCTIONS: str = (
        "قم بتحويل المبلغ إلى الحساب المعلن لدى إدارة المنصة، ثم أرسل رقم عملية التحويل "
        "للإدارة لتأكيد التفعيل."
    )

    # Course marketplace: teachers sell courses and the platform keeps a share.
    COURSE_PAYMENTS_ENABLED: bool = True
    # Percentage of every paid course purchase kept by the platform (0-100).
    PLATFORM_COMMISSION_PERCENT: int = 20
    # Days an earning stays on hold before it can be withdrawn (refund window).
    EARNINGS_HOLD_DAYS: int = 14
    # Smallest payout a teacher may request.
    MIN_PAYOUT_AMOUNT: int = 10000

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        return _stable_database_url(value)

    @field_validator("UPLOAD_DIR", mode="after")
    @classmethod
    def validate_upload_dir(cls, value: str) -> str:
        return _stable_upload_dir(value)

    @field_validator("FRONTEND_DIST_DIR", mode="after")
    @classmethod
    def validate_frontend_dist_dir(cls, value: str) -> str:
        """Empty keeps the development default next to the backend folder."""
        if not value:
            return str(BACKEND_DIR.parent / "academic_frontend" / "dist")
        path = Path(value).expanduser()
        if not path.is_absolute():
            path = BACKEND_DIR / path
        return str(path)

    @field_validator("CORS_ORIGINS", "ALLOWED_HOSTS", mode="before")
    @classmethod
    def validate_lists(cls, value):
        return _csv_list(value)

    # ---- Derived helpers ----
    @property
    def IS_SQLITE(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def IS_POSTGRES(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")

    @property
    def IS_PRODUCTION(self) -> bool:
        return self.ENVIRONMENT.lower() == "production" or (
            self.ENVIRONMENT.lower() != "development" and not self.DEBUG
        )

    @property
    def AI_SIMULATION_ALLOWED(self) -> bool:
        """Whether a placeholder response may replace a provider failure.

        Production never simulates, even when the flag is set explicitly: the
        paper has to be marked failed so the teacher retries instead of
        reviewing fabricated content.
        """
        if self.IS_PRODUCTION:
            return False
        if self.AI_ALLOW_SIMULATED_RESPONSE is not None:
            return self.AI_ALLOW_SIMULATED_RESPONSE
        return True

    @property
    def SQLALCHEMY_DATABASE_URL(self) -> str:
        """Database URL with an explicit driver for PostgreSQL."""
        return _database_engine(self.DATABASE_URL)

    def engine_options(self) -> dict:
        """Engine keyword arguments for the current database backend."""
        options: dict = {"echo": self.DB_ECHO, "future": True}
        if self.IS_SQLITE:
            options["connect_args"] = {"check_same_thread": False, "timeout": self.DB_CONNECT_TIMEOUT}
            return options
        options.update({
            "pool_pre_ping": True,
            "pool_size": self.DB_POOL_SIZE,
            "max_overflow": self.DB_MAX_OVERFLOW,
            "pool_recycle": self.DB_POOL_RECYCLE,
            "pool_timeout": self.DB_POOL_TIMEOUT,
        })
        if self.IS_POSTGRES:
            options["connect_args"] = {"connect_timeout": self.DB_CONNECT_TIMEOUT}
        return options

    class Config:
        env_file = str(BACKEND_DIR / ".env")
        env_file_encoding = "utf-8"


settings = Settings()