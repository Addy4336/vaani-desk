"""LLM tools: check free slots, propose a booking, confirm it. Confirmation goes through ConfirmGate."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from pipecat.adapters.schemas.function_schema import FunctionSchema
from pipecat.adapters.schemas.tools_schema import ToolsSchema

from app import phrases, store
from app.config import LANGS, Tenant
from app.gate import ConfirmGate
from app.lang import CallLanguage

SCHEMAS = ToolsSchema(
    standard_tools=[
        FunctionSchema(
            name="get_free_slots",
            description="List the free appointment times for today or a given date (YYYY-MM-DD).",
            properties={"date": {"type": ["string", "null"], "description": "YYYY-MM-DD. Omit or null for today."}},
            required=[],
        ),
        FunctionSchema(
            name="propose_booking",
            description="Propose a booking with the caller's details. This does NOT book anything. Read the details back to the caller and wait for their yes.",
            properties={
                "name": {"type": "string", "description": "The caller's own name, as they said it. Ask for it first; never a placeholder such as unknown"},
                "service": {"type": "string", "description": "One of the listed services"},
                "slot": {"type": "string", "description": "A free time such as 17:00"},
                "date": {"type": ["string", "null"], "description": "YYYY-MM-DD. Omit or null for today."},
                "language": {"type": "string", "enum": ["gu", "hi", "en"], "description": "The language you are speaking to the caller right now"},
            },
            required=["name", "service", "slot", "language"],
        ),
        FunctionSchema(
            name="confirm_booking",
            description="Confirm the proposed booking. Only after the caller said yes in their reply. Needs the token from propose_booking.",
            properties={
                "token": {"type": "string"},
                "language": {"type": "string", "enum": ["gu", "hi", "en"], "description": "The language you are speaking to the caller right now"},
            },
            required=["token", "language"],
        ),
    ]
)


class BookingTools:
    def __init__(self, tenant: Tenant, call_id: str, gate: ConfirmGate, db_path: str | None = None):
        self.tenant, self.call_id, self.gate, self.db_path = tenant, call_id, gate, db_path
        self.call_lang = CallLanguage(tenant.default_language)
        self.lang = tenant.default_language  # the call's language: read-back and confirmation are spoken in it, whatever language the LLM passes

    def hear(self, text: str) -> None:
        """Called by the bot for each caller turn."""
        self.lang = self.call_lang.hear(text)

    def _today(self) -> str:
        return datetime.now(ZoneInfo(self.tenant.timezone)).strftime("%Y-%m-%d")

    def free_slots(self, date: str | None = None) -> dict:
        day = date or self._today()
        return {"date": day, "free": store.free_slots(self.tenant.slots, self.tenant.id, day, self.db_path)}

    def propose(self, name: str, service: str, slot: str, date: str | None = None, language: str | None = None) -> dict:
        if not name.strip():
            return {"ok": False, "error": "name_missing", "next": "Ask the caller for their name, then call propose_booking again."}
        day = date or self._today()
        names = {s["name"].lower(): s["name"] for s in self.tenant.services}
        names.update({s["spoken"].lower(): s["name"] for s in self.tenant.services if s["spoken"]})
        if service.lower() not in names:
            return {"ok": False, "error": "unknown_service", "services": [s["name"] for s in self.tenant.services]}
        if slot not in store.free_slots(self.tenant.slots, self.tenant.id, day, self.db_path):
            return {"ok": False, "error": "slot_not_free", "free": store.free_slots(self.tenant.slots, self.tenant.id, day, self.db_path)}
        details = {"name": name.strip()[:60], "service": names[service.lower()], "slot": slot, "day": day}
        token = self.gate.propose(details)
        result = {"ok": True, "token": token, "read_back": details, "next": "Read these details to the caller and ask them to say yes."}
        result["say"] = phrases.read_back(details["name"], self._spoken(details["service"]), day, slot, self._today(), self.lang)
        return result

    def _spoken(self, service: str) -> str:
        # the Gujarati service name is written in Gujarati letters; Hindi and English say the listed name
        return next((s["spoken"] for s in self.tenant.services if s["name"] == service and s["spoken"]), service) if self.lang == "gu" else service

    def confirm(self, token: str, language: str | None = None) -> dict:
        ok, reason, details = self.gate.confirm(token)
        if not ok:
            return {"ok": False, "error": reason}
        booked = store.book(self.tenant.id, details["day"], details["slot"], details["name"], details["service"], self.call_id, self.db_path)
        if not booked:
            return {"ok": False, "error": "slot_just_taken", "free": store.free_slots(self.tenant.slots, self.tenant.id, details["day"], self.db_path)}
        return {"ok": True, "booked": details, "say": phrases.confirmed(details["name"], self._spoken(details["service"]), details["day"], details["slot"], self._today(), self.lang)}
