from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from app.core.config import settings

# SQLite needs check_same_thread=False for the TestClient/threaded dev server.
# PostgreSQL uses a pre-ping pool with recycling so long-lived deployments
# survive database restarts and proxy idle timeouts.
engine = create_engine(settings.SQLALCHEMY_DATABASE_URL, **settings.engine_options())

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> bool:
    """Return True when a trivial query succeeds against the configured DB."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def init_db():
    """Apply the Alembic migration chain to the configured database."""
    backend_dir = Path(__file__).resolve().parents[2]
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option(
        "script_location",
        str(backend_dir / "migrations"),
    )
    config.set_main_option(
        "sqlalchemy.url",
        settings.SQLALCHEMY_DATABASE_URL.replace("%", "%%"),
    )
    command.upgrade(config, "head")
