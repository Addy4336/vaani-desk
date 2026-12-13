import asyncio
import threading
from datetime import datetime
from types import SimpleNamespace

import httpx
import pytest

from app import bot, store
from app.config import load_tenants
from app.gate import ConfirmGate
from app.tools import BookingTools


@pytest.fixture
def tenant():
    return load_tenants("tenants.yaml")["dr_shah_dental"]


def frozen(y, mo, d, h, mi):
    return lambda tz: datetime(y, mo, d, h, mi, tzinfo=tz)


def test_past_slot_today_and_past_date_are_refused(tenant, tmp_path):
    tools = BookingTools(tenant, "c1", ConfirmGate(), str(tmp_path / "t.db"), clock=frozen(2026, 12, 13, 15, 30))
    free = tools.free_slots()["free"]
    assert "10:00" not in free and "15:30" not in free and "17:00" in free
    assert tools.propose("Ravi", "Root canal", "10:00")["error"] == "slot_not_free"
    assert tools.propose("Ravi", "Root canal", "17:00", "2026-12-12")["error"] == "date_in_past"
    assert tools.free_slots("2026-12-12")["error"] == "date_in_past"
    assert tools.propose("Ravi", "Root canal", "10:00", "2026-12-14")["ok"]


def test_a_date_that_does_not_exist_is_refused_not_crashed(tenant, tmp_path):
    tools = BookingTools(tenant, "c1", ConfirmGate(), str(tmp_path / "t.db"), clock=frozen(2026, 1, 10, 9, 0))
    assert tools.propose("Ravi", "Root canal", "10:00", "2026-02-30")["error"] == "invalid_date"
    assert tools.free_slots("2026-02-30")["error"] == "invalid_date"


def test_a_supabase_timeout_is_not_reported_as_a_taken_slot(tenant, monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k")
    monkeypatch.setattr(store.httpx, "get", lambda url, **kw: httpx.Response(200, json=[], request=httpx.Request("GET", url)))
    monkeypatch.setattr(store.httpx, "post", lambda *a, **k: (_ for _ in ()).throw(httpx.ReadTimeout("slow")))
    gate = ConfirmGate()
    tools = BookingTools(tenant, "c1", gate)
    token = tools.propose("Ravi", "Root canal", "10:00", "2030-01-01")["token"]
    gate.note_user_turn()
    assert tools.confirm(token)["error"] == "store_unavailable"


def test_two_concurrent_bookings_of_one_slot_give_exactly_one_success(tmp_path):
    db, results, start = str(tmp_path / "t.db"), [], threading.Barrier(2)

    def go(n):
        start.wait()
        results.append(store.book("dr", "2030-01-01", "10:00", f"N{n}", "Root canal", f"c{n}", db))

    threads = [threading.Thread(target=go, args=(n,)) for n in range(2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == [False, True]


class _Events:
    def __init__(self):
        self.handlers = {}

    def event_handler(self, name):
        return lambda f: self.handlers.setdefault(name, f)


def test_an_empty_caller_turn_after_the_read_back_does_not_count_as_a_yes(tenant, monkeypatch, tmp_path):
    """Drives run_bot's real handlers with the pipeline faked out (no keys, no network)."""
    monkeypatch.setattr(store, "DB_PATH", str(tmp_path / "t.db"))
    user, assistant, transport, functions, results = _Events(), _Events(), _Events(), {}, []
    transport.input = transport.output = lambda: None
    llm = SimpleNamespace(register_function=functions.__setitem__, push_frame=lambda f: asyncio.sleep(0))
    for name, fake in {"build_llm": lambda p: llm, "build_stt": lambda t: None, "build_tts": lambda *a: None, "SileroVADAnalyzer": lambda: None,
                       "LLMUserAggregatorParams": lambda **k: None, "LLMContextAggregatorPair": lambda *a, **k: (user, assistant),
                       "Pipeline": lambda p: None, "PipelineWorker": lambda *a, **k: None}.items():
        monkeypatch.setattr(bot, name, fake)

    def params(**arguments):
        async def cb(result, properties=None):
            results.append(result)
        return SimpleNamespace(arguments=arguments, result_callback=cb, llm=llm)

    class Runner:
        def __init__(self, **k): pass
        async def add_workers(self, w): pass
        async def run(self):
            await functions["propose_booking"](params(name="Ravi", service="Root canal", slot="10:00", date="2030-01-01", language="en"))
            await user.handlers["on_user_turn_stopped"](None, None, SimpleNamespace(content=""))
            await functions["confirm_booking"](params(token=results[0]["token"], language="en"))

    monkeypatch.setattr(bot, "WorkerRunner", Runner)
    loop = asyncio.new_event_loop()  # not asyncio.run: that clears the global loop other tests rely on
    loop.run_until_complete(bot.run_bot(transport, "c1", tenant, "h", "web"))
    loop.close()
    assert results[1]["error"] == "caller_has_not_replied_yet"


def test_unpadded_morning_slot_counts_as_passed_in_the_afternoon(tenant, tmp_path):
    from dataclasses import replace

    t = replace(tenant, slots=("9:00", "17:00"))
    tools = BookingTools(t, "c1", ConfirmGate(), str(tmp_path / "t.db"), clock=frozen(2026, 12, 13, 14, 30))
    assert tools.free_slots()["free"] == ["17:00"]


@pytest.mark.parametrize("lang,word", [("gu", "સમય"), ("hi", "समय"), ("en", "passed")])
def test_confirm_refuses_a_slot_that_passed_while_the_caller_was_deciding(tenant, tmp_path, lang, word):
    now = [datetime(2026, 12, 13, 16, 50)]
    db = str(tmp_path / "t.db")
    g = ConfirmGate()
    tools = BookingTools(tenant, "c1", g, db, clock=lambda tz: now[0].replace(tzinfo=tz))
    tools.lang = lang
    r = tools.propose("Ravi", "Root canal", "17:00", "2026-12-13")
    assert r["ok"]
    g.note_user_turn()
    now[0] = datetime(2026, 12, 13, 17, 5)  # the caller took 15 minutes to say yes
    out = tools.confirm(r["token"])
    assert out["ok"] is False and out["error"] == "slot_passed" and word in out["next"]
    assert "17:00" in store.free_slots(tenant.slots, tenant.id, "2026-12-13", db)  # nothing was booked
