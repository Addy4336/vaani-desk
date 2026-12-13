"""LLM tools: check free slots, propose a booking, confirm it. Confirmation goes through ConfirmGate."""

from __future__ import annotations

from datetime import date, datetime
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
    def __init__(self, tenant: Tenant, call_id: str, gate: ConfirmGate, db_path: str | None = None, clock=datetime.now):
        self.tenant, self.call_id, self.gate, self.db_path, self.clock = tenant, call_id, gate, db_path, clock
        self.call_lang = CallLanguage(tenant.default_language)
        self.lang = tenant.default_language  # the call's language: read-back and confirmation are spoken in it, whatever language the LLM passes

    def hear(self, text: str) -> None:
        """Called by the bot for each caller turn."""
        self.lang = self.call_lang.hear(text)

    def _now(self) -> datetime:
        return self.clock(ZoneInfo(self.tenant.timezone))

    def _today(self) -> str:
        return self._now().strftime("%Y-%m-%d")

    def _day(self, given: str | None) -> tuple[str, dict | None]:
        """The day as YYYY-MM-DD, or an error the LLM can relay when it is not a real date or has passed."""
        try:
            day = date.fromisoformat(given).isoformat() if given else self._today()  # normalised, so one day is one key in the unique index
        except ValueError:
            return "", {"ok": False, "error": "invalid_date", "next": "That date does not exist. Ask the caller which date they want."}
        if day < self._today():
            return day, {"ok": False, "error": "date_in_past", "next": "That date has already passed. Ask the caller for a date from today on."}
        return day, None

    def _gone(self, day: str, slot: str) -> bool:
        """The slot's day is today and its time has been reached (past days are refused by _day)."""
        now = self._now()
        return day == now.strftime("%Y-%m-%d") and tuple(map(int, slot.split(":"))) <= (now.hour, now.minute)  # compared as numbers: as strings "9:00" sorts after "14:00"

    def _open(self, day: str) -> list[str]:
        """Free slots, without the ones already gone today."""
        return [s for s in store.free_slots(self.tenant.slots, self.tenant.id, day, self.db_path) if not self._gone(day, s)]

    def free_slots(self, date: str | None = None) -> dict:
        day, err = self._day(date)
        return err or {"date": day, "free": self._open(day)}

    def propose(self, name: str, service: str, slot: str, date: str | None = None, language: str | None = None) -> dict:
        if not name.strip():
            return {"ok": False, "error": "name_missing", "next": "Ask the caller for their name, then call propose_booking again."}
        day, err = self._day(date)
        if err:
            return err
        names = {s["name"].lower(): s["name"] for s in self.tenant.services}
        names.update({s["spoken"].lower(): s["name"] for s in self.tenant.services if s["spoken"]})
        if service.lower() not in names:
            return {"ok": False, "error": "unknown_service", "services": [s["name"] for s in self.tenant.services]}
        free = self._open(day)
        if slot not in free:
            return {"ok": False, "error": "slot_not_free", "free": free}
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
        if self._day(details["day"])[1] or self._gone(details["day"], details["slot"]):  # the caller may have taken minutes to say yes
            return {"ok": False, "error": "slot_passed", "next": "Say this to the caller, then offer another time: " + phrases.slot_passed(self.lang)}
        booked = store.book(self.tenant.id, details["day"], details["slot"], details["name"], details["service"], self.call_id, self.db_path)
        if booked is None:
            return {"ok": False, "error": "store_unavailable", "next": "Tell the caller plainly that the booking system is busy and the booking is NOT made; ask them to try again in a minute or call back."}
        if not booked:
            return {"ok": False, "error": "slot_just_taken", "free": self._open(details["day"])}
        return {"ok": True, "booked": details, "say": phrases.confirmed(details["name"], self._spoken(details["service"]), details["day"], details["slot"], self._today(), self.lang)}
