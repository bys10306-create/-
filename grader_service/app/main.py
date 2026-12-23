import hashlib
import hmac
import io
import json
import os
import threading
import time
from contextlib import asynccontextmanager
from urllib.parse import urlparse

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, ValidationError

from . import config, grader, jobs, llm
from .schemas import GradeRequest, RegradeRequest


@asynccontextmanager
async def lifespan(_):
    jobs.init()
    yield


app = FastAPI(title="AI Handwriting Grader", version="0.2.0", lifespan=lifespan)


# ---- حد الطلبات لكل عنوان IP (حماية أمام المفتاح عند النشر) ----
_rate_lock = threading.Lock()
_rate_hits: dict = {}


def _client_key(request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@app.middleware("http")
async def rate_limit(request, call_next):
    limit = config.RATE_LIMIT_PER_MINUTE
    if limit > 0 and request.url.path != "/health":
        key = _client_key(request)
        now = time.monotonic()
        with _rate_lock:
            hits = [stamp for stamp in _rate_hits.get(key, []) if now - stamp < 60]
            if len(hits) >= limit:
                retry = max(1, int(60 - (now - hits[0])))
                return JSONResponse(
                    {"detail": "too many requests"},
                    status_code=429,
                    headers={"Retry-After": str(retry)},
                )
            hits.append(now)
            _rate_hits[key] = hits
    return await call_next(request)


def require_key(x_api_key: str = Header(default="")):
    if not config.API_KEY:
        raise HTTPException(500, "SERVICE_API_KEY is not configured")
    if not hmac.compare_digest(x_api_key, config.API_KEY):
        raise HTTPException(401, "invalid api key")


def _callback_allowed(url: str) -> bool:
    host = urlparse(url).hostname or ""
    return bool(config.ALLOWED_CALLBACK_HOSTS) and host in config.ALLOWED_CALLBACK_HOSTS


def _check_callback(url: str | None):
    if not url:
        return
    # بلا سرّ يصبح التوقيع بمفتاح فارغ ويمكن لأي أحد تزويره.
    if not config.WEBHOOK_SECRET:
        raise HTTPException(500, "WEBHOOK_SECRET is not configured")
    if not _callback_allowed(url):
        raise HTTPException(400, "callback host not allowed")


def send_webhook(url: str, payload: dict):
    body = json.dumps(payload, ensure_ascii=False).encode()
    sig = hmac.new(config.WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    headers = {"Content-Type": "application/json", "X-Signature": f"sha256={sig}"}
    for attempt in range(3):
        try:
            r = httpx.post(url, content=body, headers=headers, timeout=15)
            if r.status_code < 300:
                return
        except httpx.HTTPError:
            pass
        if attempt < 2:
            time.sleep(2 ** attempt)


def _run(jid: str, kind: str, external_id: str, callback_url: str | None, work):
    jobs.update(jid, "processing")
    base = {"job_id": jid, "external_id": external_id, "kind": kind}
    llm.reset_usage()
    try:
        result = work().model_dump()
        result["kind"] = kind
        # كم كلّفت هذه المهمة من توكنات (وكلفتها بالدولار إن حُددت الأسعار).
        result["usage"] = llm.take_usage()
        jobs.update(jid, "done", result=result)
        payload = {**base, "status": "done", "result": result}
    except Exception as e:  # noqa: BLE001
        jobs.update(jid, "failed", error=str(e))
        payload = {**base, "status": "failed", "error": str(e)}
    if callback_url:
        send_webhook(callback_url, payload)


def run_job(jid: str, req: GradeRequest, images: list[bytes]):
    _run(jid, "grade", req.external_id, req.callback_url,
         lambda: grader.run_pipeline(req, images))


def run_regrade_job(jid: str, req: RegradeRequest):
    _run(jid, "regrade", req.external_id, req.callback_url,
         lambda: grader.run_regrade(req))


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/grade", status_code=202, dependencies=[Depends(require_key)])
async def submit(
    background: BackgroundTasks,
    payload: str = Form(..., description="GradeRequest كـ JSON"),
    files: list[UploadFile] = File(...),
):
    try:
        req = GradeRequest.model_validate_json(payload)
    except ValidationError as e:
        # e.json() يحوّل الاستثناءات داخل الأخطاء إلى نص؛ e.errors() قد لا يُسلسَل.
        raise HTTPException(422, json.loads(e.json(include_url=False)))

    _check_callback(req.callback_url)
    if not 1 <= len(files) <= config.MAX_IMAGES:
        raise HTTPException(400, f"files must be 1..{config.MAX_IMAGES}")

    images = []
    for f in files:
        raw = await f.read()
        if len(raw) > config.MAX_IMAGE_MB * 1024 * 1024:
            raise HTTPException(413, "image too large")
        try:
            Image.open(io.BytesIO(raw)).verify()
        except Exception:
            raise HTTPException(400, f"{f.filename}: not a valid image")
        images.append(raw)

    jid = jobs.create(req.external_id)
    background.add_task(run_job, jid, req, images)
    return {"job_id": jid, "status": "queued"}


@app.post("/regrade", status_code=202, dependencies=[Depends(require_key)])
def regrade(req: RegradeRequest, background: BackgroundTasks):
    """إعادة تصحيح سؤال واحد من أسطر محفوظة لدى المنصة (لا صور)."""
    _check_callback(req.callback_url)
    jid = jobs.create(req.external_id)
    background.add_task(run_regrade_job, jid, req)
    return {"job_id": jid, "status": "queued"}


@app.get("/grade/{job_id}", dependencies=[Depends(require_key)])
def status(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    return {
        **{k: job[k] for k in ("id", "external_id", "status", "result", "error")},
        # مراجعات المعلم المحفوظة فوق درجة النظام.
        "reviews": jobs.get_reviews(job_id),
    }


class ReviewInput(BaseModel):
    criterion_id: str
    score: float
    note: str | None = None


@app.post("/grade/{job_id}/review", dependencies=[Depends(require_key)])
def review(job_id: str, payload: ReviewInput):
    """المعلم يعتمد أو يعدّل درجة معيار؛ تُحفظ فوق درجة النظام."""
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    if job["status"] != "done" or not job["result"]:
        raise HTTPException(409, "job is not finished")
    max_points = None
    for criterion in job["result"].get("criteria", []):
        if criterion.get("id") == payload.criterion_id:
            max_points = float(criterion.get("max_points") or 0)
            break
    if max_points is None:
        raise HTTPException(404, "criterion not found")
    if not 0 <= payload.score <= max_points:
        raise HTTPException(422, f"score must be within 0..{max_points}")
    jobs.save_review(job_id, payload.criterion_id, payload.score, payload.note)
    return {"saved": True, "reviews": jobs.get_reviews(job_id)}


@app.get("/jobs", dependencies=[Depends(require_key)])
def list_jobs(limit: int = 20):
    """آخر المهام لعرضها في سجل الواجهة."""
    return jobs.list_recent(max(1, min(limit, 100)))


# ---- واجهة الويب (PWA) - تُقدَّم من نفس الخدمة، وتُسجَّل بعد كل مسارات الـ API ----
UI_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui")
if os.path.isdir(UI_DIR):
    app.mount("/", StaticFiles(directory=UI_DIR, html=True), name="ui")
