import asyncio
import threading
from dataclasses import replace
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
    tools = BookingTools(tenant, "c1", ConfirmGate(), str(tmp_path / "t.db"), clock=frozen(2026, 12, 14, 15, 30))
    free = tools.free_slots()["free"]
    assert "10:00" not in free and "15:30" not in free and "17:00" in free
    assert tools.propose("Ravi", "Root canal", "10:00")["error"] == "slot_not_free"
    assert tools.propose("Ravi", "Root canal", "17:00", "2026-12-13")["error"] == "date_in_past"
    assert tools.free_slots("2026-12-13")["error"] == "date_in_past"
    assert tools.propose("Ravi", "Root canal", "10:00", "2026-12-15")["ok"]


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
    llm = SimpleNamespace(register_function=functions.__setitem__, push_frame=lambda f: asyncio.sleep(0), event_handler=lambda name: lambda f: f)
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
    tools = BookingTools(t, "c1", ConfirmGate(), str(tmp_path / "t.db"), clock=frozen(2026, 12, 14, 14, 30))
    assert tools.free_slots()["free"] == ["17:00"]


@pytest.mark.parametrize("lang,word", [("gu", "સમય"), ("hi", "समय"), ("en", "passed")])
def test_confirm_refuses_a_slot_that_passed_while_the_caller_was_deciding(tenant, tmp_path, lang, word):
    now = [datetime(2026, 12, 14, 16, 50)]
    db = str(tmp_path / "t.db")
    g = ConfirmGate()
    tools = BookingTools(tenant, "c1", g, db, clock=lambda tz: now[0].replace(tzinfo=tz))
    tools.lang = lang
    r = tools.propose("Ravi", "Root canal", "17:00", "2026-12-14")
    assert r["ok"]
    g.note_user_turn()
    now[0] = datetime(2026, 12, 14, 17, 5)  # the caller took 15 minutes to say yes
    out = tools.confirm(r["token"])
    assert out["ok"] is False and out["error"] == "slot_passed" and word in out["next"]
    assert "17:00" in store.free_slots(tenant.slots, tenant.id, "2026-12-14", db)  # nothing was booked


def _drive_bot(monkeypatch, tenant, tmp_path, body, worker=None, phone=False, build_tts=lambda *a: None):
    """run_bot with the pipeline faked out; `body` is the fake runner's run(). Returns after run_bot ends."""
    monkeypatch.setattr(store, "DB_PATH", str(tmp_path / "t.db"))
    transport = _Events()
    transport.input = transport.output = lambda: None
    llm = SimpleNamespace(register_function=lambda *a: None, push_frame=lambda f: asyncio.sleep(0), event_handler=lambda name: lambda f: f)
    for name, fake in {"build_llm": lambda p: llm, "build_stt": lambda t: None, "build_tts": build_tts, "SileroVADAnalyzer": lambda: None,
                       "LLMUserAggregatorParams": lambda **k: None, "LLMContextAggregatorPair": lambda *a, **k: (_Events(), _Events()),
                       "Pipeline": lambda p: None, "PipelineWorker": lambda *a, **k: worker}.items():
        monkeypatch.setattr(bot, name, fake)

    class Runner:
        def __init__(self, **k): pass
        async def add_workers(self, w): pass
        async def run(self):
            await body()

    monkeypatch.setattr(bot, "WorkerRunner", Runner)
    loop = asyncio.new_event_loop()
    loop.run_until_complete(bot.run_bot(transport, "c1", tenant, "h", "web", phone=phone))
    loop.close()


def test_a_pipeline_stuck_after_the_end_frame_is_cancelled_after_the_grace(monkeypatch, tenant, tmp_path):
    monkeypatch.setattr(bot, "MAX_CALL_SECONDS", 0.05)
    monkeypatch.setattr(bot, "END_GRACE_SECONDS", 0.1)
    events = []

    class Worker:
        async def queue_frames(self, frames):
            events.append(("queued", type(frames[0]).__name__))

        async def cancel(self):
            events.append(("cancel", None))

    async def stuck():  # a hung LLM or TTS request: the EndFrame never lets the runner finish
        await asyncio.sleep(0.5)

    _drive_bot(monkeypatch, tenant, tmp_path, stuck, Worker())
    assert events == [("queued", "EndFrame"), ("cancel", None)]


def test_the_call_is_still_logged_when_saving_its_end_raises(monkeypatch, tenant, tmp_path):
    logged = []
    monkeypatch.setattr(store, "log_call", lambda *a, **k: logged.append(k))
    monkeypatch.setattr(store, "end_call", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk full")))

    async def quick():
        pass

    _drive_bot(monkeypatch, tenant, tmp_path, quick)
    assert logged[-1]["outcome"] == "answered" and "seconds" in logged[-1]  # the final record still went out


def test_confirm_refuses_when_the_day_rolled_past_midnight_while_the_caller_was_deciding(tenant, tmp_path):
    from dataclasses import replace

    t = replace(tenant, slots=("23:59",))
    now, db, g = [datetime(2026, 12, 14, 23, 58)], str(tmp_path / "t.db"), ConfirmGate()
    tools = BookingTools(t, "c1", g, db, clock=lambda tz: now[0].replace(tzinfo=tz))
    r = tools.propose("Ravi", "Root canal", "23:59", "2026-12-14")
    assert r["ok"]
    g.note_user_turn()
    now[0] = datetime(2026, 12, 15, 0, 1)  # new day: the time 23:59 is "ahead" of 00:01, so only the day check catches it
    assert tools.confirm(r["token"])["error"] == "slot_passed"
    assert "23:59" in store.free_slots(t.slots, t.id, "2026-12-14", db)  # nothing was booked


def test_two_concurrent_confirms_of_one_token_give_one_success_not_slot_taken(tenant, tmp_path):
    class Racy(ConfirmGate):
        """Parks both threads between the token check and the spend, the window a missing lock leaves open."""

        barrier = threading.Barrier(2)

        @property
        def user_turns(self):
            try:
                self.barrier.wait(0.5)  # with the lock the second thread is blocked outside, so this one times out and goes on
            except threading.BrokenBarrierError:
                pass
            return self._turns

        @user_turns.setter
        def user_turns(self, v):
            self._turns = v

    g, db, out = Racy(), str(tmp_path / "t.db"), []
    tools = BookingTools(tenant, "c1", g, db, clock=frozen(2026, 12, 14, 9, 0))
    r = tools.propose("Ravi", "Root canal", "17:00", "2026-12-14")
    g.note_user_turn()  # note_user_turn reads the property too: re-arm the barrier for the two confirms
    g.barrier = threading.Barrier(2)
    threads = [threading.Thread(target=lambda: out.append(tools.confirm(r["token"]))) for _ in range(2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(o.get("error", "ok") for o in out) == ["nothing_to_confirm", "ok"]


@pytest.mark.parametrize("hours", ["Monday to Saturday, 10 AM to 7 PM. Closed Sunday.", "Mon to Sat 10:00 to 13:30, Sunday closed", "Closed on Saturdays and Sundays."])
def test_a_day_the_business_is_closed_cannot_be_booked(tenant, tmp_path, hours):
    tools = BookingTools(replace(tenant, hours=hours), "c1", ConfirmGate(), str(tmp_path / "t.db"), clock=frozen(2026, 12, 26, 9, 0))  # a Saturday
    assert tools.propose("Ravi", "Root canal", "10:00", "2026-12-27")["error"] == "closed_that_day"
    assert tools.free_slots("2026-12-27")["error"] == "closed_that_day"
    assert tools.propose("Ravi", "Root canal", "10:00", "2026-12-28")["ok"]


def test_shorter_hours_on_a_day_do_not_close_it(tenant, tmp_path):
    t = replace(tenant, hours="Closed Monday, Sunday 7:00 to 13:00")
    tools = BookingTools(t, "c1", ConfirmGate(), str(tmp_path / "t.db"), clock=frozen(2026, 12, 26, 9, 0))
    assert tools.propose("Ravi", "Root canal", "10:00", "2026-12-27")["ok"]


def test_an_unreadable_store_is_not_reported_as_a_full_day(tenant, monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k")
    monkeypatch.setattr(store.httpx, "get", lambda *a, **k: (_ for _ in ()).throw(httpx.ReadTimeout("slow")))
    tools = BookingTools(tenant, "c1", ConfirmGate())
    tools.hear("10")
    for result in (tools.free_slots("2030-01-01"), tools.propose("Ravi", "Root canal", "10:00", "2030-01-01")):
        assert result["error"] == "store_unavailable" and "say" not in result and "free" not in result


def test_a_test_call_never_takes_the_slot(tenant, tmp_path):
    db, gate = str(tmp_path / "t.db"), ConfirmGate()
    tools = BookingTools(tenant, "web-1", gate, db, test=True)
    token = tools.propose("Ravi", "Root canal", "10:00", "2030-01-01")["token"]
    gate.note_user_turn()
    assert tools.confirm(token)["ok"]
    assert "10:00" in store.free_slots(tenant.slots, tenant.id, "2030-01-01", db)


@pytest.mark.parametrize("phone", [True, False])
def test_only_phone_calls_make_real_bookings(monkeypatch, tenant, tmp_path, phone):
    seen = {}

    def spy(*args, **kwargs):
        seen.update(kwargs)
        return BookingTools(*args, **kwargs)

    monkeypatch.setattr(bot, "BookingTools", spy)

    async def quick():
        pass

    _drive_bot(monkeypatch, tenant, tmp_path, quick, phone=phone)
    assert seen["test"] is not phone


def test_a_call_that_cannot_start_leaves_no_open_call(monkeypatch, tenant, tmp_path):
    def broken(*a):
        raise ValueError("no voice")

    async def quick():
        pass

    with pytest.raises(ValueError, match="no voice"):
        _drive_bot(monkeypatch, tenant, tmp_path, quick, build_tts=broken)
    assert store.minutes_today(open_seconds=300, web=False) == 0


def test_a_test_booking_is_saved_labelled_and_ignored_by_the_free_slots(tenant, monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k")
    asked, sent = [], []

    def get(url, **kw):
        asked.append(kw["params"])
        return httpx.Response(200, json=[], request=httpx.Request("GET", url))

    def post(url, **kw):
        sent.append(kw["json"])
        return httpx.Response(201, request=httpx.Request("POST", url))

    monkeypatch.setattr(store.httpx, "get", get)
    monkeypatch.setattr(store.httpx, "post", post)
    gate = ConfirmGate()
    tools = BookingTools(tenant, "web-1", gate, test=True)
    token = tools.propose("Ravi", "Root canal", "10:00", "2030-01-01")["token"]
    gate.note_user_turn()
    assert tools.confirm(token)["ok"]
    assert sent[0]["test"] is True and all(q["test"] == "is.false" for q in asked)


def test_a_taken_slot_with_an_unreadable_list_is_not_a_full_day(tenant, tmp_path, monkeypatch):
    gate = ConfirmGate()
    tools = BookingTools(tenant, "c1", gate, str(tmp_path / "t.db"))
    token = tools.propose("Ravi", "Root canal", "10:00", "2030-01-01")["token"]
    gate.note_user_turn()
    monkeypatch.setattr(store, "book", lambda *a, **k: False)  # someone else took it
    monkeypatch.setattr(store, "free_slots", lambda *a, **k: None)  # and the list cannot be read
    result = tools.confirm(token)
    assert result["error"] == "slot_just_taken" and "free" not in result and "full" in result["next"]
