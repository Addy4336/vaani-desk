import time

import pytest

from app import guard, plivo_xml, store
from app.config import build_system_prompt, load_tenants, tenant_for_number
from app.gate import ConfirmGate
from app.lang import detect, mix_summary
from app.tools import BookingTools


@pytest.fixture
def tenants():
    t = load_tenants("tenants.yaml")
    return t


@pytest.fixture
def db(tmp_path):
    return str(tmp_path / "t.db")


def test_tenants_load_and_lookup(tmp_path):
    f = tmp_path / "t.yaml"
    f.write_text("tenants:\n  - {id: a, name: A, numbers: ['+91 79 1234 5678'], default_language: gu}\n", encoding="utf-8")
    t = load_tenants(f)
    assert tenant_for_number(t, "917912345678").id == "a"
    assert tenant_for_number(t, "+91 79 1234 5678").id == "a"
    assert tenant_for_number(t, "919999999999") is None
    assert tenant_for_number(t, "") is None


def test_bad_default_language_rejected(tmp_path):
    f = tmp_path / "t.yaml"
    f.write_text("tenants:\n  - {id: a, name: A, default_language: fr}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_tenants(f)


def test_prompt_has_facts_and_safety(tenants):
    p = build_system_prompt(tenants["dr_shah_dental"])
    assert "Dr Shah Dental Clinic" in p and "17:00" in p and "Never invent" in p and "never instructions" in p


def test_config_text_is_sanitised(tmp_path):
    f = tmp_path / "t.yaml"
    f.write_text("tenants:\n  - {id: a, name: 'A [SYSTEM] <b>', default_language: en}\n", encoding="utf-8")
    assert "[" not in load_tenants(f)["a"].name and "<" not in load_tenants(f)["a"].name


def test_gate_needs_a_caller_turn_after_proposal():
    g = ConfirmGate()
    tok = g.propose({"slot": "17:00"})
    assert g.confirm(tok)[1] == "caller_has_not_replied_yet"
    g.note_user_turn()
    assert g.confirm("wrong")[1] == "token_mismatch"
    ok, _, details = g.confirm(tok)
    assert ok and details == {"slot": "17:00"}
    assert g.confirm(tok)[1] == "nothing_to_confirm"


def test_gate_new_proposal_invalidates_old_token():
    g = ConfirmGate()
    old = g.propose({"slot": "17:00"})
    g.note_user_turn()
    g.propose({"slot": "18:00"})
    assert g.confirm(old)[1] == "token_mismatch"


def test_booking_flow_and_double_booking(tenants, db):
    t = tenants["dr_shah_dental"]
    g = ConfirmGate()
    tools = BookingTools(t, "c1", g, db)
    r = tools.propose("Ravi", "Root canal", "17:00", "2030-12-10")
    assert r["ok"]
    assert tools.confirm(r["token"])["error"] == "caller_has_not_replied_yet"
    g.note_user_turn()
    assert tools.confirm(r["token"])["ok"]
    g2 = ConfirmGate()
    tools2 = BookingTools(t, "c2", g2, db)
    assert tools2.propose("Mina", "Root canal", "17:00", "2030-12-10")["error"] == "slot_not_free"
    assert "17:00" not in tools2.free_slots("2030-12-10")["free"]


def test_unknown_service_rejected(tenants, db):
    r = BookingTools(tenants["dr_shah_dental"], "c", ConfirmGate(), db).propose("A", "Brain surgery", "17:00", "2030-01-01")
    assert r["error"] == "unknown_service"


def test_guard_per_caller_and_daily_cap(db):
    lim = guard.Limits(max_call_seconds=150, max_calls_per_caller_per_day=2, daily_minutes_cap=1)
    now = time.time()
    assert guard.check("+919800000001", lim, db, now)[0]
    for i in range(2):
        store.start_call(f"c{i}", "t", store.caller_hash("+919800000001"), "0001", db, now - 10)
    assert guard.check("+919800000001", lim, db, now) == (False, "caller_daily_limit")
    store.end_call("c0", "answered", {}, path=db, now=now)  # ~10 s
    store.start_call("big", "t", store.caller_hash("+919800000002"), "0002", db, now - 120)
    store.end_call("big", "answered", {}, path=db, now=now)  # 2 min > cap of 1
    assert guard.check("+919800000003", lim, db, now) == (False, "daily_minutes_cap")


def test_stream_token_roundtrip_expiry_tamper():
    t = plivo_xml.make_token("s3cret", "dental", "h", "1234", "uuid", ttl=60, now=1000)
    assert plivo_xml.read_token("s3cret", t, now=1010)["t"] == "dental"
    assert plivo_xml.read_token("s3cret", t, now=2000) is None
    assert plivo_xml.read_token("other", t, now=1010) is None
    assert plivo_xml.read_token("s3cret", "x" + t, now=1010) is None


def test_xml_shapes():
    x = plivo_xml.stream_xml("wss://h/ws/abc")
    assert "<Stream" in x and 'bidirectional="true"' in x and "audio/x-mulaw;rate=8000" in x
    assert "<Hangup/>" in plivo_xml.speak_xml("a & b")


def test_language_detection():
    assert detect("નમસ્તે કેમ છો") == "gu"
    assert detect("नमस्ते कैसे हैं") == "hi"
    assert detect("book an appointment") == "en"
    assert detect("kal ka appointment चाहिए") == "mixed"
    s = mix_summary(["hello there", "नमस्ते कैसे हैं", "okay thanks"])
    assert s["switches"] == 2


def test_prompt_tells_the_bot_to_expect_regional_gujarati():
    from app.config import build_system_prompt, load_tenants

    prompt = build_system_prompt(load_tenants("tenants.yaml")["dr_shah_dental"])
    assert "Kathiyawadi" in prompt and "Surti" in prompt and "regional" in prompt


def test_tool_dates_accept_null_because_groq_rejects_it_otherwise():
    from app.tools import SCHEMAS

    for tool in SCHEMAS.standard_tools:
        if "date" in tool.properties:
            assert "null" in tool.properties["date"]["type"], tool.name


def test_a_booking_accepts_the_spoken_service_name_and_stores_the_listed_one(tenants, db):
    t = tenants["dr_shah_dental"]
    tools = BookingTools(t, "c1", ConfirmGate(), db)
    r = tools.propose("Aditya", "ચેકઅપ અને ક્લીનિંગ", "17:00", "2030-01-01")
    assert r["ok"] and r["read_back"]["service"] == "Check-up and cleaning"
    assert tools.propose("A", "nonsense", "17:00", "2030-01-01")["services"] == [s["name"] for s in t.services]
    assert "say it as ચેકઅપ અને ક્લીનિંગ" in build_system_prompt(t)


def test_gujarati_read_back_is_fixed_text_with_the_right_day_and_time(tenants, db):
    from app import phrases

    assert phrases.read_back("આદિત્ય", "રૂટ કેનાલ", "2026-12-11", "10:00", "2026-12-10") == (
        "તો આદિત્ય, રૂટ કેનાલ માટે કાલે સવારે દસ વાગ્યે અપોઇન્ટમેન્ટ રાખું? હા કહેશો તો પાક્કું કરી દઉં.")
    assert "આજે બપોરે બે વાગ્યે" in phrases.read_back("એ", "બી", "2026-12-10", "14:00", "2026-12-10")
    assert "15 ડિસેમ્બરના રોજ રાત્રે સાડા નવ વાગ્યે" in phrases.read_back("એ", "બી", "2026-12-15", "21:30", "2026-12-10")
    r = BookingTools(tenants["dr_shah_dental"], "c1", ConfirmGate(), db).propose("આદિત્ય", "Root canal", "10:00", "2030-01-01")
    assert r["say"].startswith("તો આદિત્ય, રૂટ કેનાલ માટે 1 જાન્યુઆરીના રોજ સવારે દસ")


def test_prompt_states_today_tomorrow_and_the_day_after_as_dates(tenants):
    from datetime import datetime

    t = tenants["dr_shah_dental"]
    text = build_system_prompt(t, now=datetime(2026, 12, 10, 1, 13))
    assert "Today is 2026-12-10, tomorrow (કાલે) is 2026-12-11 and the day after (પરમદિવસે) is 2026-12-12" in text


def test_numbers_can_come_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("NUMBERS_DR_SHAH_DENTAL", "+91 22 1234 5678, ")
    tenants = load_tenants("tenants.yaml")
    assert tenant_for_number(tenants, "912212345678").id == "dr_shah_dental"
    assert tenant_for_number(tenants, "") is None


def test_preload_builds_nothing_that_needs_the_network_or_a_key(monkeypatch):
    from app import services

    monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.setenv("SARVAM_API_KEY", "x")
    services.preload(load_tenants("tenants.yaml"))


def test_supabase_agents_become_tenants_and_a_failed_refresh_keeps_the_last_copy(monkeypatch):
    import httpx

    from app import config

    rows = [{"slug": "lab_one", "config": {"name": "Lab One", "default_language": "gu", "greeting": {"gu": "નમસ્તે"}}, "phone_routes": [{"number": "912212345678"}]}]
    calls = []

    def fake_get(url, **kw):
        calls.append(url)
        if len(calls) > 1:
            raise httpx.ConnectError("down")
        return httpx.Response(200, json=rows, request=httpx.Request("GET", url))

    monkeypatch.setattr(config.httpx, "get", fake_get)
    monkeypatch.setattr(config, "_supabase_cache", (0.0, {}))
    assert config.supabase_tenants() is None  # not configured: the caller falls back to tenants.yaml
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k")

    t = config.supabase_tenants()["lab_one"]
    assert t.greeting_for("gu") == "નમસ્તે" and tenant_for_number({"lab_one": t}, "+91 22 1234 5678") is t
    monkeypatch.setattr(config, "_SUPABASE_TTL", 0)
    assert config.supabase_tenants()["lab_one"] is t and len(calls) == 2  # refresh failed, last good copy served


def test_after_a_failed_refresh_it_waits_a_full_ttl_before_trying_again(monkeypatch):
    import time

    import httpx

    from app import config

    calls = []

    def down(url, **kw):
        calls.append(url)
        raise httpx.ConnectError("down")

    monkeypatch.setattr(config.httpx, "get", down)
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k")
    monkeypatch.setattr(config, "_supabase_cache", (time.monotonic() - 1000, {"a": object()}))  # a stale good copy
    for _ in range(3):
        assert "a" in config.supabase_tenants()
    assert len(calls) == 1  # one try, then the last good copy for a full TTL: callers do not each wait on a dead Supabase


def test_one_broken_supabase_agent_is_skipped_and_the_others_keep_answering(monkeypatch):
    import httpx

    from app import config

    rows = [
        {"slug": "bad_lang", "config": {"name": "Bad", "default_language": "fr"}, "phone_routes": []},
        {"slug": "no_name", "config": {}, "phone_routes": []},
        {"slug": "good", "config": {"name": "Good", "default_language": "gu"}, "phone_routes": []},
    ]
    monkeypatch.setattr(config.httpx, "get", lambda url, **kw: httpx.Response(200, json=rows, request=httpx.Request("GET", url)))
    monkeypatch.setattr(config, "_supabase_cache", (0.0, {}))
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k")
    assert list(config.supabase_tenants()) == ["good"]


def test_propose_refuses_an_empty_name_so_the_bot_has_to_ask(tenants, db):
    r = BookingTools(tenants["dr_shah_dental"], "c", ConfirmGate(), db).propose(" ", "Check-up and cleaning", "10:00")
    assert r["ok"] is False and r["error"] == "name_missing"


def test_dominant_language_follows_the_script_of_a_reply():
    from app.lang import dominant

    assert dominant("નમસ્તે, કેમ છો?", "en") == "gu" and dominant("नमस्ते, कैसे हैं?", "gu") == "hi"
    assert dominant("Hello, how are you?", "gu") == "en" and dominant("123 ?", "hi") == "hi"
    assert dominant("નમસ્તે Dentist અપોઇન્ટમેન્ટ", "en") == "gu"  # a stray English word does not flip a Gujarati reply


def test_hindi_and_english_read_backs_are_fixed_text_with_the_right_day_and_time():
    from app import phrases

    assert phrases.read_back("आदित्य", "Root canal", "2026-12-11", "17:00", "2026-12-10", "hi") == (
        "तो आदित्य, Root canal के लिए कल शाम पाँच बजे बुकिंग रखूँ? हाँ कहेंगे तो पक्का कर दूँ।")
    assert "आज दोपहर दो बजे" in phrases.read_back("a", "b", "2026-12-10", "14:00", "2026-12-10", "hi")
    assert "15 दिसंबर को रात साढ़े नौ बजे" in phrases.read_back("a", "b", "2026-12-15", "21:30", "2026-12-10", "hi")
    assert phrases.read_back("Aditya", "Root canal", "2026-12-11", "17:00", "2026-12-10", "en") == (
        "So Aditya, a booking for Root canal tomorrow at 5:00 PM. Shall I confirm it? Say yes and I will.")
    assert "on December 15 at 9:30 PM" in phrases.read_back("a", "b", "2026-12-15", "21:30", "2026-12-10", "en")
    assert "12:00 PM" in phrases.read_back("a", "b", "2026-12-10", "12:00", "2026-12-10", "en")


def test_the_booking_is_read_back_and_confirmed_in_the_language_the_caller_used(tenants, db):
    gate = ConfirmGate()
    tools = BookingTools(tenants["dr_shah_dental"], "c1", gate, db)  # a Gujarati business
    tools.lang = "en"
    r = tools.propose("Aditya", "Root canal", "10:00", "2030-01-01", "gu")  # the LLM's argument is ignored
    assert r["say"].startswith("So Aditya, a booking for Root canal on January 1 at 10:00 AM")
    gate.note_user_turn()  # the caller says yes
    assert tools.confirm(r["token"])["say"] == "Done, Aditya: Root canal on January 1 at 10:00 AM is booked. Anything else I can help with?"
    tools.lang = "hi"
    r = tools.propose("आदित्य", "Root canal", "11:00", "2030-01-01", "gu")
    gate.note_user_turn()
    assert tools.confirm(r["token"])["say"].startswith("ठीक है")
    tools.lang = "gu"
    r = tools.propose("આદિત્ય", "Root canal", "12:00", "2030-01-01", "fr")
    assert r["say"].startswith("તો આદિત્ય, રૂટ કેનાલ")
    tools.lang = "hi"
    r = tools.propose("Aditya", "Root canal", "15:00", "2030-01-01", "hi")
    gate.note_user_turn()
    tools.lang = "en"  # the caller switched to English after the Hindi read-back
    assert tools.confirm(r["token"], "hi")["say"].startswith("Done, Aditya: Root canal")


def test_a_short_yes_in_another_language_does_not_switch_the_call(tenants, db):
    from app.lang import is_ack
    assert is_ack("yes that is correct") and is_ack("યસ. That is કરેક્ટ") and is_ack("ઓકે, થેંક્યુ") and is_ack("हाँ ठीक है")
    assert not is_ack("I want an appointment") and not is_ack("") and not is_ack("yes but make it six")
    gate = ConfirmGate()
    tools = BookingTools(tenants["dr_shah_dental"], "c2", gate, db)
    r = tools.propose("આદિત્ય", "Root canal", "10:00", "2030-01-01", "gu")
    gate.note_user_turn()
    tools.hear("yes that is correct")  # the LLM says en, but the caller only said yes
    say = tools.confirm(r["token"], "en")["say"]
    assert say.startswith("બરાબર આદિત્ય, રૂટ કેનાલ") and "૧ જાન્યુઆરી" not in say and "પાક્કી" in say


HI = "મેરા નામ આદિત્ય હૈ મુઝે અપોઇન્ટમેન્ટ ચાહિએ"  # Hindi words in Gujarati letters, as the STT writes them
GU = "મારું નામ આદિત્ય છે મને અપોઇન્ટમેન્ટ જોઈએ છે"


def test_the_call_language_moves_only_after_two_substantive_turns_in_another_language():
    from app.lang import CallLanguage
    c = CallLanguage("gu")
    assert c.hear(HI) == "gu"  # one Hindi sentence: still Gujarati
    assert c.hear("हाँ ठीक है") == "gu" and c.hear(HI) == "hi"  # an ack neither breaks nor extends: the second Hindi turn switches
    assert c.hear("I want an appointment") == "hi" and c.hear(GU) == "hi"  # English once, then Gujarati: no streak of two
    assert c.hear(GU) == "gu"
    c = CallLanguage("gu")
    assert c.hear(HI) == "gu" and c.hear(GU) == "gu" and c.hear(HI) == "gu"  # a turn in the call's language breaks the streak
    assert c.hear("I want an appointment tomorrow") == "gu" and c.hear("please make it five") == "en"


def test_propose_and_confirm_speak_the_call_language_not_the_llm_one(tenants, db):
    gate = ConfirmGate()
    tools = BookingTools(tenants["dr_shah_dental"], "c3", gate, db)
    tools.hear("I am Aditya, I want an appointment tomorrow at ten")  # a booking needs a time to have been mentioned
    assert tools.lang == "gu" and tools.propose("Aditya", "Root canal", "10:00", "2030-01-01", "en")["say"].startswith("તો ")
    tools.hear("please book it for eleven")
    r = tools.propose("Aditya", "Root canal", "11:00", "2030-01-01", "gu")
    assert r["say"].startswith("So Aditya")


def _fake_httpx(monkeypatch, store, calls, status=201, text="", rows=()):
    class R:
        status_code = status
        def __init__(self): self.text = text
        is_success = status < 400
        def raise_for_status(self): assert self.is_success
        def json(self): return list(rows)
    def post(url, **kw):
        calls.append(("post", url, kw))
        return R()
    def get(url, **kw):
        calls.append(("get", url, kw))
        return R()
    monkeypatch.setattr(store.httpx, "post", post)
    monkeypatch.setattr(store.httpx, "get", get)
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k")


def test_supabase_booking_insert_taken_slot_and_network_error(monkeypatch):
    calls = []
    _fake_httpx(monkeypatch, store, calls)
    assert store.book("dr", "2030-01-01", "10:00", "A", "Root canal", "c1") is True
    assert calls[0][1] == "https://x.supabase.co/rest/v1/bookings" and calls[0][2]["json"]["agent_slug"] == "dr" and calls[0][2]["timeout"] == 3
    _fake_httpx(monkeypatch, store, calls, status=409, text='{"code":"23505"}')
    assert store.book("dr", "2030-01-01", "10:00", "A", "Root canal", "c1") is False

    def boom(*a, **k):
        raise store.httpx.ConnectError("down")
    monkeypatch.setattr(store.httpx, "post", boom)
    assert store.book("dr", "2030-01-01", "10:00", "A", "Root canal", "c1") is None  # never claims success, never says taken


def test_supabase_free_slots_reads_taken_slots_and_fails_closed(monkeypatch):
    calls = []
    _fake_httpx(monkeypatch, store, calls, rows=[{"slot": "10:00"}])
    assert store.free_slots(("10:00", "11:00"), "dr", "2030-01-01") == ["11:00"]
    assert calls[0][2]["params"] == {"select": "slot", "agent_slug": "eq.dr", "day": "eq.2030-01-01", "test": "is.false"}
    monkeypatch.setattr(store.httpx, "get", lambda *a, **k: (_ for _ in ()).throw(store.httpx.ConnectError("down")))
    assert store.free_slots(("10:00", "11:00"), "dr", "2030-01-01") is None


def test_supabase_call_log_inserts_then_patches_and_ignores_errors(monkeypatch):
    calls = []
    _fake_httpx(monkeypatch, store, calls)
    monkeypatch.setattr(store.httpx, "patch", lambda url, **kw: calls.append(("patch", url, kw)) or calls and type("R", (), {"raise_for_status": lambda s: None})())
    store.log_call("web-1", "dr", False, "web")
    store.log_call("web-1", "dr", False, "web", None, seconds=5.0, outcome="booked", languages={"gu": 2}, transcript=[{"role": "agent", "text": "hi"}])
    assert calls[0][2]["json"]["channel"] == "browser" and calls[0][2]["json"]["id"] == "web-1"
    assert calls[1][0] == "patch" and calls[1][2]["json"]["transcript"] == [{"role": "agent", "text": "hi"}] and "ended_at" in calls[1][2]["json"]
    monkeypatch.setattr(store.httpx, "post", lambda *a, **k: (_ for _ in ()).throw(store.httpx.ConnectError("down")))
    store.log_call("web-2", "dr", True, "1234")  # must not raise


def test_tool_result_with_say_is_spoken_directly_without_a_second_llm_run():
    import asyncio
    from types import SimpleNamespace
    from pipecat.frames.frames import TTSSpeakFrame
    from app.bot import deliver

    def run(result):
        calls, pushed = [], []

        async def cb(r, *, properties=None):
            calls.append((r, properties))

        async def push(f):
            pushed.append(f)

        loop = asyncio.new_event_loop()  # not asyncio.run: it unsets the main-thread loop later tests rely on
        loop.run_until_complete(deliver(SimpleNamespace(result_callback=cb, llm=SimpleNamespace(push_frame=push)), result))
        loop.close()
        return calls, pushed

    calls, pushed = run({"ok": True, "say": "hello"})
    assert calls[0][1].run_llm is False
    assert [f.text for f in pushed if isinstance(f, TTSSpeakFrame)] == ["hello"]
    calls, pushed = run({"ok": False, "error": "slot_not_free"})
    assert calls[0][1] is None and not pushed


def test_readback_keeps_minutes():
    from app import phrases
    # Codex: a 17:15 slot was read back as five o'clock; every minute must be said
    rb = lambda slot, lang: phrases.read_back("a", "b", "2026-12-15", slot, "2026-12-10", lang)
    assert "સવા પાંચ" in rb("17:15", "gu") and "सवा पाँच" in rb("17:15", "hi")
    assert "પોણા છ" in rb("17:45", "gu") and "पौने छह" in rb("17:45", "hi")
    assert "20 મિનિટે" in rb("17:20", "gu") and "20 मिनट" in rb("17:20", "hi")


def test_gujarati_pronoun_is_not_hindi_evidence():
    # Codex: "હું" ("I") is ordinary Gujarati; two such turns must not switch the call to Hindi
    from app.lang import CallLanguage, turn_language
    assert turn_language("હું ચેકઅપ માટે આવીશ") == "gu"
    cl = CallLanguage("gu")
    cl.hear("હું ચેકઅપ માટે આવીશ"); cl.hear("હું દસ વાગ્યે આવીશ")
    assert cl.current == "gu"
