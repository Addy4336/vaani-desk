"""SQLite storage for calls and bookings. Callers are stored hashed, never as raw numbers."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from contextlib import contextmanager

DB_PATH = os.getenv("DB_PATH", "data/vaani.db")
SALT = os.getenv("CALLER_HASH_SALT", "vaani-local-salt")

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
  id TEXT PRIMARY KEY, tenant TEXT NOT NULL, caller_hash TEXT NOT NULL, caller_tail TEXT,
  started REAL NOT NULL, ended REAL, seconds REAL DEFAULT 0, outcome TEXT, lang_stats TEXT, summary TEXT
);
CREATE TABLE IF NOT EXISTS bookings (
  id INTEGER PRIMARY KEY AUTOINCREMENT, tenant TEXT NOT NULL, call_id TEXT, name TEXT,
  service TEXT, slot TEXT, day TEXT, created REAL NOT NULL,
  UNIQUE (tenant, day, slot)
);
CREATE INDEX IF NOT EXISTS idx_calls_started ON calls(started);
CREATE INDEX IF NOT EXISTS idx_calls_caller ON calls(caller_hash, started);
"""


def caller_hash(number: str) -> str:
    return hashlib.sha256((SALT + "".join(c for c in number if c.isdigit())).encode()).hexdigest()[:16]


@contextmanager
def conn(path: str | None = None):
    path = path or DB_PATH
    if path != ":memory:":
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    c = sqlite3.connect(path, timeout=10)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    try:
        yield c
        c.commit()
    finally:
        c.close()


def start_call(call_id: str, tenant: str, chash: str, tail: str, path: str | None = None, now: float | None = None) -> None:
    with conn(path) as c:
        c.execute(
            "INSERT OR IGNORE INTO calls (id, tenant, caller_hash, caller_tail, started) VALUES (?,?,?,?,?)",
            (call_id, tenant, chash, tail, now or time.time()),
        )


def end_call(call_id: str, outcome: str, lang_stats: dict, summary: str = "", path: str | None = None, now: float | None = None) -> None:
    now = now or time.time()
    with conn(path) as c:
        c.execute(
            "UPDATE calls SET ended=?, seconds=?-started, outcome=?, lang_stats=?, summary=? WHERE id=?",
            (now, now, outcome, json.dumps(lang_stats, ensure_ascii=False), summary, call_id),
        )


def calls_today(caller: str, path: str | None = None, now: float | None = None) -> int:
    since = (now or time.time()) - 86400
    with conn(path) as c:
        return c.execute("SELECT COUNT(*) FROM calls WHERE caller_hash=? AND started>=?", (caller_hash(caller), since)).fetchone()[0]


def minutes_today(path: str | None = None, now: float | None = None) -> float:
    now = now or time.time()
    since = now - 86400
    with conn(path) as c:
        row = c.execute("SELECT COALESCE(SUM(COALESCE(seconds, 0)),0) FROM calls WHERE started>=?", (since,)).fetchone()
    return row[0] / 60


def free_slots(tenant_slots: tuple[str, ...], tenant: str, day: str, path: str | None = None) -> list[str]:
    with conn(path) as c:
        taken = {r["slot"] for r in c.execute("SELECT slot FROM bookings WHERE tenant=? AND day=?", (tenant, day))}
    return [s for s in tenant_slots if s not in taken]


def book(tenant: str, day: str, slot: str, name: str, service: str, call_id: str | None, path: str | None = None) -> bool:
    """Returns False if the slot is already taken (unique constraint, so races are safe)."""
    try:
        with conn(path) as c:
            c.execute(
                "INSERT INTO bookings (tenant, call_id, name, service, slot, day, created) VALUES (?,?,?,?,?,?,?)",
                (tenant, call_id, name, service, slot, day, time.time()),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def recent_calls(limit: int = 50, path: str | None = None) -> list[dict]:
    with conn(path) as c:
        rows = c.execute("SELECT * FROM calls ORDER BY started DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def recent_bookings(limit: int = 50, path: str | None = None) -> list[dict]:
    with conn(path) as c:
        rows = c.execute("SELECT * FROM bookings ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]
