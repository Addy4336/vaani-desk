"""An agent set to Hindi or English must work like the Gujarati one: its prompt, service names, name check and browser calls."""

import re
from dataclasses import replace

import pytest

from app.config import build_system_prompt, load_tenants
from app.gate import ConfirmGate
from app.tools import BookingTools

CLINIC = load_tenants()["dr_shah_dental"]
GUJARATI = re.compile(r"[\u0a80-\u0aff]")


def _tools(lang, tmp_path):
    return BookingTools(replace(CLINIC, default_language=lang), "c", ConfirmGate(), str(tmp_path / "t.db"))


def test_a_hindi_agent_says_the_service_in_hindi(tmp_path):
    tools = _tools("hi", tmp_path)
    r = tools.propose("रोहन", "चेकअप और क्लीनिंग", "17:00", "2030-01-01")  # the model may pass the Hindi name
    assert r["say"].startswith("तो रोहन, चेकअप और क्लीनिंग के लिए") and not re.search("[A-Za-z]", r["say"])
    assert r["read_back"]["service"] == "Check-up and cleaning"


def test_the_prompt_teaches_only_the_agents_own_language():
    hi, en = (build_system_prompt(replace(CLINIC, default_language=lang)) for lang in ("hi", "en"))
    assert "say it as चेकअप और क्लीनिंग" in hi and "tomorrow (कल)" in hi and "शाम पाँच बजे" in hi and "male form" in hi
    assert "say it as" not in en and "5:00 PM" in en
    for prompt in (hi, en):  # what is left in Gujarati: the three closings and the one example of a language switch
        assert len(GUJARATI.findall(prompt)) < 40


@pytest.mark.parametrize("lang,asked,wanted,given", [
    ("hi", "आपका नाम क्या है?", "मुझे कल शाम पांच बजे checkup का appointment चाहिए.", "रोहन शर्मा"),
    ("en", "May I have your name, please?", "I want a checkup appointment tomorrow at five in the evening.", "Sarah Thomas"),
    ("gu", "આપનું નામ શું છે?", "મારે કાલે સાંજે પાંચ વાગ્યે ચેકઅપ જોઈએ છે", "રવિ પટેલ"),
])
def test_no_booking_under_a_name_the_caller_never_gave(tmp_path, lang, asked, wanted, given):
    """Test calls of 28 Dec: the model proposed for "unknown" in English and for a name out of its own prompt in Hindi."""
    tools = _tools(lang, tmp_path)
    tools.hear(wanted)
    r = tools.propose("આદિત્ય", "Check-up and cleaning", "17:00", "2030-01-01")
    assert r["error"] == "name_missing" and r["say"] == asked and tools.gate.pending is None
    tools.said(r["say"])
    tools.hear(wanted)  # asked, but answered with something else: a placeholder is still not a name
    assert tools.propose("User", "Check-up and cleaning", "17:00", "2030-01-01")["error"] == "name_missing"
    tools.hear(given)
    assert tools.propose(given, "Check-up and cleaning", "17:00", "2030-01-01")["ok"]


def test_a_name_given_without_being_asked_is_enough(tmp_path):
    tools = _tools("en", tmp_path)
    tools.hear("Rohan here, a checkup tomorrow at five please")
    assert tools.propose("Rohan", "Check-up and cleaning", "17:00", "2030-01-01")["ok"]


@pytest.mark.parametrize("passed,slot", [("11:00 AM", "11:00"), ("5:00 PM", "17:00"), ("12 p.m.", "12:00"), ("17:00", "17:00")])
def test_a_slot_written_the_english_way_is_the_same_slot(tmp_path, passed, slot):
    """Test calls of 28 Dec: 11:00 was free, but "11:00 AM" was refused as not available."""
    r = _tools("en", tmp_path).propose("Sarah", "Check-up and cleaning", passed, "2030-01-01")
    assert r["ok"] and r["read_back"]["slot"] == slot
