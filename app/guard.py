"""Spend guard: the prepaid balance must not be drained by loops, abuse or a viral call.

Checked in /answer (and /api/offer for browser sessions, keyed "web:<ip>") BEFORE a stream is opened, so a refused call costs only the ring, not STT/LLM/TTS.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from app import store


@dataclass(frozen=True)
class Limits:
    max_call_seconds: int = int(os.getenv("MAX_CALL_SECONDS", "300"))
    max_calls_per_caller_per_day: int = int(os.getenv("MAX_CALLS_PER_CALLER_PER_DAY", "3"))
    daily_minutes_cap: float = float(os.getenv("DAILY_MINUTES_CAP", "40"))  # phone calls only
    daily_web_minutes_cap: float = float(os.getenv("DAILY_WEB_MINUTES_CAP", "20"))  # browser sessions, so tests cannot use up the phone line's minutes


def check(caller: str, limits: Limits | None = None, path: str | None = None, now: float | None = None) -> tuple[bool, str]:
    limits = limits or Limits()
    web = caller.startswith("web:")
    known = web or any(c.isdigit() for c in caller)  # hidden numbers would all share one hash and block each other
    if known and store.calls_today(caller, path=path, now=now) >= limits.max_calls_per_caller_per_day:
        return False, "caller_daily_limit"
    cap = limits.daily_web_minutes_cap if web else limits.daily_minutes_cap
    if store.minutes_today(path=path, now=now, open_seconds=limits.max_call_seconds, web=web) >= cap:
        return False, "daily_minutes_cap"
    return True, "ok"
