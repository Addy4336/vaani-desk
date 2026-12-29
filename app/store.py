"""SQLite storage for calls and bookings. Callers are stored hashed, never as raw numbers."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone

import httpx
from loguru import logger

DB_PATH = os.getenv("DB_PATH", "data/vaani.db")
SALT = os.getenv("CALLER_HASH_SALT") or ("vaani-local-salt" if os.getenv("APP_ENV") in ("dev", "test") else "")
if not SALT:  # a public default salt would let anyone reverse the hashes of 10-digit numbers
    raise RuntimeError("CALLER_HASH_SALT is not set: add a long random value to the env (APP_ENV=dev allows a local default)")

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
    """HMAC of the caller's digits; a browser key ("web:<ip>") is hashed whole so IPs don't collapse to digits."""
    key = number if number.startswith("web:") else "".join(c for c in number if c.isdigit())
    return hmac.new(SALT.encode(), key.encode(), hashlib.sha256).hexdigest()[:16]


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


# The spend guard (calls_today / minutes_today) always reads local SQLite, even when Supabase holds the history: it must work offline and stay fast.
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


def minutes_today(path: str | None = None, now: float | None = None, open_seconds: float = 0, web: bool = False) -> float:
    """open_seconds: what a call with no end yet counts as (live, or its process was killed before end_call).
    web: count browser sessions (ids "web-...") instead of phone calls; each has its own daily cap."""
    now = now or time.time()
    since = now - 86400
    with conn(path) as c:
        row = c.execute(
            "SELECT COALESCE(SUM(CASE WHEN ended IS NULL THEN ? ELSE COALESCE(seconds, 0) END),0) FROM calls WHERE started>=? AND (id LIKE 'web-%') = ?",
            (open_seconds, since, int(web)),
        ).fetchone()
    return row[0] / 60


def _sb() -> tuple[str, dict] | None:
    """REST base and headers when Supabase is configured (the same env as config.supabase_tenants), else None."""
    url, key = os.getenv("SUPABASE_URL", ""), os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        return None
    return f"{url.rstrip('/')}/rest/v1", {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json", "Prefer": "return=minimal"}


def free_slots(tenant_slots: tuple[str, ...], tenant: str, day: str, path: str | None = None) -> list[str] | None:
    """None when the store could not be read: unknown is neither free nor full."""
    if sb := _sb():
        try:
            r = httpx.get(f"{sb[0]}/bookings", params={"select": "slot", "agent_slug": f"eq.{tenant}", "day": f"eq.{day}", "test": "is.false"}, headers=sb[1], timeout=3)
            r.raise_for_status()
            taken = {row["slot"] for row in r.json()}
        except Exception as e:
            logger.warning(f"supabase slots not read: {e}")
            return None
    else:
        with conn(path) as c:
            taken = {r["slot"] for r in c.execute("SELECT slot FROM bookings WHERE tenant=? AND day=?", (tenant, day))}
    return [s for s in tenant_slots if s not in taken]


def book(tenant: str, day: str, slot: str, name: str, service: str, call_id: str | None, path: str | None = None, test: bool = False) -> bool | None:
    """True if booked, False if the slot is already taken (unique constraint, so races are safe), None if the store could not be reached.
    test: a browser test call's booking, which is listed but never takes the slot."""
    if sb := _sb():
        row = {"agent_slug": tenant, "call_id": call_id, "name": name, "service": service, "day": day, "slot": slot, **({"test": True} if test else {})}
        try:
            r = httpx.post(f"{sb[0]}/bookings", json=row, headers=sb[1], timeout=3)
            if r.status_code == 409 and "23505" not in r.text:  # not a taken slot: the call row is missing, so book without the link
                r = httpx.post(f"{sb[0]}/bookings", json={**row, "call_id": None}, headers=sb[1], timeout=3)
            if r.is_success or (r.status_code == 409 and "23505" in r.text):
                return r.is_success
            error = f"{r.status_code} {r.text[:200]}"
        except Exception as e:
            error = repr(e)
        logger.error(f"booking not saved, store unavailable ({error}): call={call_id} day={day} slot={slot}")  # for the owner to reconcile by hand
        return None
    if test:  # the local store has no bookings page to label it on, so there is nothing to keep
        return True
    try:
        with conn(path) as c:
            c.execute(
                "INSERT INTO bookings (tenant, call_id, name, service, slot, day, created) VALUES (?,?,?,?,?,?,?)",
                (tenant, call_id, name, service, slot, day, time.time()),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def log_call(call_id: str, tenant: str, phone: bool, tail: str, started_at: float | None = None, **ended) -> None:
    """Supabase call history: insert at call start, or PATCH the end fields (ended_at, seconds, outcome, languages, transcript). Failures are logged and ignored."""
    sb = _sb()
    if not sb:
        return
    try:
        if ended:
            r = httpx.patch(f"{sb[0]}/calls", params={"id": f"eq.{call_id}"}, json={"ended_at": datetime.now(timezone.utc).isoformat(), **ended}, headers=sb[1], timeout=3)
        else:
            row = {"id": call_id, "agent_slug": tenant, "channel": "phone" if phone else "browser", "caller_tail": tail, "started_at": datetime.fromtimestamp(started_at or time.time(), timezone.utc).isoformat()}
            r = httpx.post(f"{sb[0]}/calls", json=row, headers=sb[1], timeout=3)
        r.raise_for_status()
    except Exception as e:
        logger.error(f"supabase call log not written: {e}")


def recent_calls(limit: int = 50, path: str | None = None) -> list[dict]:
    with conn(path) as c:
        rows = c.execute("SELECT * FROM calls ORDER BY started DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def recent_bookings(limit: int = 50, path: str | None = None) -> list[dict]:
    with conn(path) as c:
        rows = c.execute("SELECT * FROM bookings ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]
