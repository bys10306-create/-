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
