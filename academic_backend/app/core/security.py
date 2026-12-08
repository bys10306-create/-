from datetime import datetime, timedelta
from typing import Optional
import logging
import secrets
import bcrypt
from jose import JWTError, jwt
from app.core.config import settings

logger = logging.getLogger(__name__)
MIN_SECRET_KEY_LENGTH = 32


def _get_jwt_secret() -> str:
    """Return the JWT signing key without reusing the AI service credential."""
    configured_secret = settings.JWT_SECRET_KEY.strip()

    if configured_secret:
        if len(configured_secret) < MIN_SECRET_KEY_LENGTH:
            raise RuntimeError(
                "JWT_SECRET_KEY must contain at least 32 characters"
            )
        return configured_secret

    if not settings.DEBUG:
        raise RuntimeError(
            "JWT_SECRET_KEY must be configured when DEBUG is disabled"
        )

    # Keep local development usable without a checked-in secret. This key is
    # random and changes whenever the process restarts.
    logger.warning(
        "JWT_SECRET_KEY is not configured; using an ephemeral development key. "
        "Set JWT_SECRET_KEY in .env for persistent sessions."
    )
    return secrets.token_urlsafe(32)


SECRET_KEY = _get_jwt_secret()
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8")[:72], bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8")[:72], hashed.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None