"""Code-enforced confirm gate for bookings.

The LLM may propose a booking, but only code decides whether it can be confirmed:
  * a proposal creates a token bound to the exact details (hash),
  * confirmation needs that token AND at least one real caller turn after the proposal,
  * any new proposal replaces the old one, so details cannot be swapped after the caller said yes.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass


def details_hash(details: dict) -> str:
    return hashlib.sha256(json.dumps(details, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


@dataclass
class Pending:
    details: dict
    token: str
    turn_at_propose: int


class ConfirmGate:
    def __init__(self) -> None:
        self.user_turns = 0
        self.pending: Pending | None = None
        self._lock = threading.Lock()  # confirm runs in a worker thread: check-and-spend must be one step

    def note_user_turn(self) -> None:
        self.user_turns += 1

    def propose(self, details: dict) -> str:
        token = details_hash(details)
        with self._lock:  # a confirm running in a worker thread must not clear a newer proposal
            self.pending = Pending(dict(details), token, self.user_turns)
        return token

    def confirm(self, token: str) -> tuple[bool, str, dict | None]:
        with self._lock:
            return self._confirm(token)

    def _confirm(self, token: str) -> tuple[bool, str, dict | None]:
        p = self.pending
        if p is None:
            return False, "nothing_to_confirm", None
        if token != p.token:
            return False, "token_mismatch", None
        if self.user_turns <= p.turn_at_propose:
            return False, "caller_has_not_replied_yet", None
        self.pending = None
        return True, "ok", p.details
