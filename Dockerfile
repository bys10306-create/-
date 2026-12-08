# syntax=docker/dockerfile:1
# Production image: builds the React frontend, then serves it and the API
# from a single FastAPI process.

# ---- Stage 1: build the frontend -------------------------------------------------
FROM node:20-alpine AS frontend

WORKDIR /build
COPY academic_frontend/package.json academic_frontend/package-lock.json ./
RUN npm ci
COPY academic_frontend/ ./
# The SPA calls the API on the same origin, so no base URL is baked in.
RUN npm run build

# ---- Stage 2: runtime -----------------------------------------------------------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FRONTEND_DIST_DIR=/app/frontend_dist

WORKDIR /app

# curl is used by the container healthcheck.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY academic_backend/requirements-prod.txt ./
RUN pip install --no-cache-dir -r requirements-prod.txt

COPY academic_backend/alembic.ini ./
COPY academic_backend/migrations ./migrations
COPY academic_backend/app ./app

# Non-root user: the uploads volume must be writable by this uid.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data/uploads \
    && chown -R appuser:appuser /data
USER appuser

COPY --from=frontend --chown=appuser:appuser /build/dist /app/frontend_dist

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

# Migrations are applied explicitly (docker-compose "migrate" service), so
# RUN_MIGRATIONS_ON_STARTUP stays False in production.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--proxy-headers", "--forwarded-allow-ips", "*"]
