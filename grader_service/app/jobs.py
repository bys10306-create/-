import json
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager

from . import config

_lock = threading.Lock()


@contextmanager
def _conn():
    # "with sqlite3.connect()" يثبّت المعاملة فقط ولا يغلق الاتصال؛ نغلقه صراحةً.
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        with c:
            yield c
    finally:
        c.close()


def init():
    with _lock, _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, external_id TEXT, status TEXT,
            result TEXT, error TEXT, created_at REAL, updated_at REAL)"""
        )
        # مراجعات المعلم فوق درجة النظام: درجة معدلة + ملاحظة لكل معيار.
        c.execute(
            """CREATE TABLE IF NOT EXISTS reviews(
            job_id TEXT, criterion_id TEXT, score REAL, note TEXT, reviewed_at REAL,
            PRIMARY KEY(job_id, criterion_id))"""
        )
        c.execute(
            "UPDATE jobs SET status='failed', error='interrupted by restart', updated_at=? "
            "WHERE status IN ('queued','processing')", (time.time(),))


def create(external_id: str) -> str:
    jid = uuid.uuid4().hex
    now = time.time()
    with _lock, _conn() as c:
        c.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?)",
                  (jid, external_id, "queued", None, None, now, now))
    return jid


def update(jid: str, status: str, result=None, error=None):
    with _lock, _conn() as c:
        c.execute(
            "UPDATE jobs SET status=?, result=?, error=?, updated_at=? WHERE id=?",
            (status, json.dumps(result, ensure_ascii=False) if result else None,
             error, time.time(), jid))


def get(jid: str):
    with _lock, _conn() as c:
        r = c.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["result"] = json.loads(d["result"]) if d["result"] else None
    return d


def list_recent(limit: int = 20) -> list:
    """آخر المهام (للسجل في الواجهة)."""
    with _lock, _conn() as c:
        rows = c.execute(
            "SELECT id, external_id, status, error, created_at, updated_at "
            "FROM jobs ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def save_review(job_id: str, criterion_id: str, score: float, note: str | None) -> None:
    """ثبّت مراجعة المعلم لمعيار (تستبدل السابقة لنفس المعيار)."""
    with _lock, _conn() as c:
        c.execute(
            "INSERT INTO reviews(job_id, criterion_id, score, note, reviewed_at) "
            "VALUES(?,?,?,?,?) ON CONFLICT(job_id, criterion_id) "
            "DO UPDATE SET score=excluded.score, note=excluded.note, reviewed_at=excluded.reviewed_at",
            (job_id, criterion_id, score, note, time.time()),
        )


def get_reviews(job_id: str) -> list:
    with _lock, _conn() as c:
        rows = c.execute(
            "SELECT criterion_id, score, note, reviewed_at FROM reviews WHERE job_id=? "
            "ORDER BY criterion_id",
            (job_id,),
        ).fetchall()
    return [dict(row) for row in rows]
