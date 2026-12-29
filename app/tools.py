"""LLM tools: check free slots, propose a booking, confirm it. Confirmation goes through ConfirmGate."""

from __future__ import annotations

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

from pipecat.adapters.schemas.function_schema import FunctionSchema
from pipecat.adapters.schemas.tools_schema import ToolsSchema

from app import phrases, store
from app.reply_guard import honest, spoken_clock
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


_UNREADABLE = {"ok": False, "error": "store_unavailable",
               "next": "Tell the caller plainly that the booking system is busy, so you cannot see the free times; ask them to try again in a minute. Do not say the day is full."}


# The hour words as the recogniser writes them: digits aside, Gujarati, Hindi and English, the last also in Gujarati letters.
_HOUR_WORDS = {
    word: hour
    for hour, words in enumerate(
        ("એક एक one વન", "બે दो two ટુ", "ત્રણ तीन three થ્રી", "ચાર चार four ફોર", "પાંચ पाँच पांच five ફાઇવ ફાઈવ",
         "છ छह छः six સિક્સ", "સાત सात seven સેવન", "આઠ आठ eight એઇટ એઈટ", "નવ नौ nine નાઇન નાઈન", "દસ दस ten ટેન",
         "અગિયાર અગ્યાર ग्यारह eleven ઇલેવન ઈલેવન", "બાર बारह twelve noon ટ્વેલ્વ"), start=1)
    for word in words.split()
}
_YES = set("હા હાં હાજી જી બરાબર ઓકે સાચું ઠીક પાક્કું કન્ફર્મ યસ યા yes yeah yep ok okay sure correct confirm confirmed हाँ हां हा जी ठीक सही बिल्कुल ओके".split())
_NAME = re.compile(r"નામ|નેમ|नाम|नेम|\bname\b", re.IGNORECASE)
_NOBODY = {"unknown", "user", "caller", "customer", "patient", "guest", "name"}  # what models put when they have no name
_NO = set("ના નહીં નહી નથી બીજો બીજા બીજી no not another other नहीं नही मत दूसरा".split())


def _words(text: str) -> list[str]:
    return [w for w in re.split(r"[\s.,!?।:;\"'-]+", text.lower()) if w]


def _hours(text: str) -> set[int]:
    words = _words(text)
    digits = {int(n) for n in re.findall(r"\d+", text)}
    return digits | {_HOUR_WORDS[w] for word in words for w in (word, word if word == "છે" else word.removesuffix("ે")) if w in _HOUR_WORDS}  # દસે = at ten; છે is "is", not six


def _slot24(slot: str) -> str:
    """The slot as HH:MM. In English calls the model passes "5:00 PM", as it says it."""
    m = re.fullmatch(r"\s*(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?\s*", slot, re.IGNORECASE)
    return f"{int(m[1]) % 12 + 12 * (m[3].lower() == 'p'):02d}:{m[2] or '00'}" if m else slot


_DAY = r"(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?s?\b"
_DAYS = rf"{_DAY}(?:\s*(?:and|&)\s*{_DAY})*"  # not a comma: "Closed Monday, Sunday 7 to 1" leaves Sunday open


def _closed_days(hours: str) -> set[int]:
    """Weekdays (Monday is 0) that the opening hours call closed: "Closed Sunday" or "Sunday closed"."""
    # shortcut: English wording only, and no ranges or "Mon to Sat" read as closing Sunday; add a closed-days field to the agent form when that is not enough
    found = re.findall(rf"\bclosed\s*(?:on\s+|:\s*)?({_DAYS})|\b({_DAYS})\s*(?:is\s+|are\s+|:\s*)?closed", hours.lower())
    names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    return {names.index(d[:3]) for pair in found for d in re.findall(_DAY, " ".join(pair))}


def _is_yes(text: str) -> bool:
    words = set(_words(text))
    return "?" not in text and bool(words & _YES) and not words & _NO


class BookingTools:
    def __init__(self, tenant: Tenant, call_id: str, gate: ConfirmGate, db_path: str | None = None, clock=datetime.now, test: bool = False):
        self.tenant, self.call_id, self.gate, self.db_path, self.clock = tenant, call_id, gate, db_path, clock
        self.test = test  # a browser test call: its booking is labelled and never takes the slot
        self.call_lang = CallLanguage(tenant.default_language)
        self.caller_hours: set[int] = set()  # every hour the caller has named
        self.caller_last: str | None = None  # None until a caller has been heard
        self.caller_words: set[str] = set()
        self.name_asked = False  # someone on the call has said the word "name"
        self.agent_last = ""
        self.booked = False  # a booking was saved on this call
        self.lang = tenant.default_language  # the call's language: read-back and confirmation are spoken in it, whatever language the LLM passes

    def hear(self, text: str) -> None:
        """Called by the bot for each caller turn."""
        if not self.tenant.fixed_language:  # noise on a phone line read as Hindi or English and flipped a chosen language
            self.lang = self.call_lang.hear(text)
        self.caller_last = text
        self.caller_hours |= _hours(text)
        self.caller_words |= set(_words(text))
        self.name_asked = self.name_asked or bool(_NAME.search(text))

    def said(self, text: str) -> None:
        """Called by the bot for each agent reply."""
        self.agent_last = text
        self.name_asked = self.name_asked or bool(_NAME.search(text))

    def _name_given(self, name: str) -> bool:
        """The name came from the caller: they said it, or the call got to asking for it. Letters alone cannot decide, the recogniser and the model spell names differently."""
        words = set(_words(name))
        return not words <= _NOBODY and (self.name_asked or bool(self.caller_words & words))

    def _caller_chose(self, slot: str) -> bool:
        """The caller named this hour, or said yes when it was the only one offered. The model never picks a time for them."""
        hour = int(slot.split(":")[0]) if slot[:1].isdigit() else -1
        same = {hour, hour % 12 or 12}
        if same & self.caller_hours:
            return True
        offered = _hours(self.agent_last)
        return _is_yes(self.caller_last or "") and len(offered) == 1 and bool(same & offered)

    def check_reply(self, text: str) -> str:
        """The code rules on what the model wrote, for this call's language and state."""
        return honest(spoken_clock(text, self.lang), self.lang, self.booked)

    def _now(self) -> datetime:
        return self.clock(ZoneInfo(self.tenant.timezone))

    def _today(self) -> str:
        return self._now().strftime("%Y-%m-%d")

    def _day(self, given: str | None) -> tuple[str, dict | None]:
        """The day as YYYY-MM-DD, or an error the LLM can relay when it is not a real date or has passed."""
        try:
            day = date.fromisoformat(given.strip(" ,.;")).isoformat() if given else self._today()  # normalised, so one day is one key in the unique index
        except ValueError:
            return "", {"ok": False, "error": "invalid_date", "next": "That date does not exist. Ask the caller which date they want."}
        if day < self._today():
            return day, {"ok": False, "error": "date_in_past", "next": "That date has already passed. Ask the caller for a date from today on."}
        if date.fromisoformat(day).weekday() in _closed_days(self.tenant.hours):
            return day, {"ok": False, "error": "closed_that_day", "next": "The business is closed that day. Tell the caller and ask for another day."}
        return day, None

    def _gone(self, day: str, slot: str) -> bool:
        """The slot's day is today and its time has been reached (past days are refused by _day)."""
        now = self._now()
        return day == now.strftime("%Y-%m-%d") and tuple(map(int, slot.split(":"))) <= (now.hour, now.minute)  # compared as numbers: as strings "9:00" sorts after "14:00"

    def _open(self, day: str) -> list[str] | None:
        """Free slots, without the ones already gone today; None when the store could not be read."""
        free = store.free_slots(self.tenant.slots, self.tenant.id, day, self.db_path)
        return None if free is None else [s for s in free if not self._gone(day, s)]

    def free_slots(self, date: str | None = None) -> dict:
        day, err = self._day(date)
        if err:
            return err
        free = self._open(day)
        if free is None:
            return dict(_UNREADABLE)
        return {"date": day, "free": free, "say_times_as": [phrases.spoken_time(s, self.lang) for s in free]}

    def propose(self, name: str, service: str, slot: str, date: str | None = None, language: str | None = None) -> dict:
        if not name.strip():
            return {"ok": False, "error": "name_missing", "next": "Ask the caller for their name, then call propose_booking again."}
        day, err = self._day(date)
        if err:
            return err
        slot = _slot24(slot)
        names = {s["name"].lower(): s["name"] for s in self.tenant.services}
        names.update({s[key].lower(): s["name"] for s in self.tenant.services for key in ("spoken", "spoken_hi") if s[key]})
        if service.lower() not in names:
            return {"ok": False, "error": "unknown_service", "services": [s["name"] for s in self.tenant.services]}
        free = self._open(day)
        if free is None:
            return dict(_UNREADABLE)
        if self.caller_last is not None and not self._caller_chose(slot):  # a model once offered 10, then 11, to a caller asking what was free
            return {"ok": False, "error": "time_not_chosen", "free": free, "next": "The caller has not chosen a time. Wait for them to pick one.",
                    "say": phrases.free_times(free, day, self._today(), self.lang, taken=bool(self.caller_hours) and not any(self._caller_chose(s) for s in free))}
        if slot not in free:
            return {"ok": False, "error": "slot_not_free", "free": free}
        if self.caller_last is not None and not self._name_given(name):  # a model once booked for "unknown", and once for a name from its own prompt
            return {"ok": False, "error": "name_missing", "next": "The caller has not given a name. Wait for it, then call propose_booking again.", "say": phrases.ask_name(self.lang)}
        details = {"name": name.strip()[:60], "service": names[service.lower()], "slot": slot, "day": day}
        token = self.gate.propose(details)
        result = {"ok": True, "token": token, "read_back": details, "next": "Read these details to the caller and ask them to say yes."}
        result["say"] = phrases.read_back(details["name"], self._spoken(details["service"]), day, slot, self._today(), self.lang)
        return result

    def _spoken(self, service: str) -> str:
        return next((self.tenant.spoken_service(s, self.lang) for s in self.tenant.services if s["name"] == service), service)

    def confirm(self, token: str, language: str | None = None) -> dict:
        if self.caller_last is not None and not _is_yes(self.caller_last):  # a model once booked on "what other times are free"
            return {"ok": False, "error": "caller_did_not_say_yes",
                    "next": "Nothing is booked. Answer what the caller just said (call get_free_slots if they ask about times), then ask them to say yes."}
        ok, reason, details = self.gate.confirm(token)
        if not ok:
            return {"ok": False, "error": reason}
        if self._day(details["day"])[1] or self._gone(details["day"], details["slot"]):  # the caller may have taken minutes to say yes
            return {"ok": False, "error": "slot_passed", "next": "Say this to the caller, then offer another time: " + phrases.slot_passed(self.lang)}
        def save():
            return store.book(self.tenant.id, details["day"], details["slot"], details["name"], details["service"], self.call_id, self.db_path, test=self.test)

        if self.test:  # the database does not guard a test booking's slot, so look for a real one first
            free = self._open(details["day"])
            booked = None if free is None else details["slot"] in free and save()
        else:
            booked = save()
        if booked is None:
            return {"ok": False, "error": "store_unavailable", "next": "Tell the caller plainly that the booking system is busy and the booking is NOT made; ask them to try again in a minute or call back."}
        if not booked:
            free = self._open(details["day"])
            other = {"next": "That time is taken. The other free times cannot be read just now: do not say the day is full; ask the caller to try again in a minute."} if free is None else {"free": free}
            return {"ok": False, "error": "slot_just_taken", **other}
        self.booked = True
        return {"ok": True, "booked": details, "say": phrases.confirmed(details["name"], self._spoken(details["service"]), details["day"], details["slot"], self._today(), self.lang)}
