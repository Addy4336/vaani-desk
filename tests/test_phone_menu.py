"""The language menu of a phone call: 22 Dec and 28 Dec calls ran as Gujarati whatever the caller spoke."""

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app import plivo_xml, tiny_tts
from app.config import build_system_prompt, load_tenants
from app.gate import ConfirmGate
from app.tools import BookingTools

CLINIC = load_tenants()["dr_shah_dental"]


@pytest.fixture
def client(monkeypatch, tmp_path):
    from app import main

    monkeypatch.setenv("VALIDATE_PLIVO_SIGNATURE", "0")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("CALLER_HASH_SALT", "salt")
    monkeypatch.setenv("STREAM_TOKEN_SECRET", "secret")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://bot.example")
    monkeypatch.setattr(main, "missing_config", lambda: [])
    monkeypatch.setattr(main, "tenants", {"c": replace(CLINIC, numbers=("910000000001",))})
    monkeypatch.setattr(tiny_tts, "available", lambda lang: True)

    async def current():
        return main.tenants

    monkeypatch.setattr(main, "current_tenants", current)
    return TestClient(main.app)


def _lang(xml):
    token = xml.split("/ws/")[1].split("<")[0]
    return plivo_xml.read_token("secret", token).get("g", "")


CALL = {"To": "910000000001", "From": "919999900000", "CallUUID": "u1"}


def test_a_call_is_asked_for_its_language_and_goes_on_without_a_press(client):
    xml = client.post("/answer", data=CALL).text
    assert 'action="https://bot.example/answer/menu"' in xml and xml.count("<Play>") == 3
    assert xml.index("</GetInput>") < xml.index("<Stream") and _lang(xml) == ""


@pytest.mark.parametrize("key,lang", [("1", "gu"), ("2", "hi"), ("3", "en"), ("9", "")])
def test_the_key_pressed_picks_the_language(client, key, lang):
    xml = client.post("/answer/menu", data={**CALL, "Digits": key}).text
    assert "<GetInput" not in xml and _lang(xml) == lang


def test_the_hangup_notice_is_not_a_new_call(client):
    xml = client.post("/answer", data={**CALL, "Event": "Hangup"}).text
    assert "<Response/>" in xml


def test_a_chosen_language_is_not_changed_by_what_is_heard(tmp_path):
    tools = BookingTools(replace(CLINIC, fixed_language=True), "c", ConfirmGate(), str(tmp_path / "t.db"))
    for heard in ("Appoinment.", "Ute Karad.", "હમ, હમ.", "મુજે રૂટીન ચેક કર્યું"):  # from the calls of 28 Dec
        tools.hear(heard)
    assert tools.lang == "gu"
    prompt = build_system_prompt(replace(CLINIC, fixed_language=True))
    assert "Speak only Gujarati" in prompt and "switch to that language" not in prompt


def test_a_date_with_a_stray_comma_is_still_a_date(tmp_path):
    tools = BookingTools(CLINIC, "c", ConfirmGate(), str(tmp_path / "t.db"))
    assert tools._day("2030-01-02,") == ("2030-01-02", None)  # what the model sent on a simulated English call
