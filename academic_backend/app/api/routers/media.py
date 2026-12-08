"""تشغيل فيديوهات الدروس مع دعم HTTP Range.

StaticFiles في Starlette 0.35 (المثبّتة مع fastapi 0.109) تتجاهل ترويسة Range وترجع
الملف كاملاً بحالة 200، فلا يستطيع الطالب تقديم الفيديو، ويرفض Safari/iOS تشغيله أصلاً.
هذا المسار يسبق ربط /uploads في main.py فيخدم /uploads/videos/* بردود 206.
"""
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse

from app.core.config import settings

router = APIRouter(tags=["Media"])

CHUNK = 1024 * 1024
_RANGE = re.compile(r"^bytes=(\d*)-(\d*)$")
_TYPES = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
}


def _video_file(name: str) -> Path:
    base = (Path(settings.UPLOAD_DIR) / "videos").resolve()
    path = (base / name).resolve()
    if path.parent != base or not path.is_file():
        raise HTTPException(status_code=404, detail="Not Found")
    return path


def _iter_file(path: Path, start: int, length: int):
    with path.open("rb") as f:
        f.seek(start)
        remaining = length
        while remaining > 0:
            chunk = f.read(min(CHUNK, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def _parse_range(header: str, size: int) -> tuple[int, int] | None:
    """يرجع (البداية، النهاية شاملة) لنطاق واحد، أو None إن تعذّر تلبيته."""
    m = _RANGE.match(header.strip())
    if not m or size == 0:
        return None
    first, last = m.groups()
    if first == "":
        if last == "" or int(last) == 0:
            return None
        start = max(size - int(last), 0)  # bytes=-500: آخر 500 بايت
        return start, size - 1
    start = int(first)
    end = min(int(last), size - 1) if last else size - 1
    if start >= size or end < start:
        return None
    return start, end


@router.api_route("/uploads/videos/{name}", methods=["GET", "HEAD"], include_in_schema=False)
def stream_video(name: str, request: Request):
    path = _video_file(name)
    size = path.stat().st_size
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Type": _TYPES.get(path.suffix.lower(), "application/octet-stream"),
    }
    range_header = request.headers.get("range")

    if range_header is None:
        start, end, status = 0, size - 1, 200
    else:
        parsed = _parse_range(range_header, size)
        if parsed is None:
            return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"})
        (start, end), status = parsed, 206
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"

    length = max(end - start + 1, 0)
    headers["Content-Length"] = str(length)
    if request.method == "HEAD":
        return Response(status_code=status, headers=headers)
    return StreamingResponse(_iter_file(path, start, length), status_code=status, headers=headers)
