"""Abuse and secret-handling guards for a public deployment (see docs/SECURITY.md)."""

import importlib
import time

import pytest
from fastapi.testclient import TestClient

from tests.test_api import client, web  # noqa: F401  (fixtures)


def test_offer_rate_limit_429_on_seventh_call_from_one_ip(web, monkeypatch):
    r, calls = web()
    for _ in range(5):
        r, calls = web()
    assert r.status_code == 200 and len(calls) == 6
    r, calls = web()
    assert r.status_code == 429 and "rate_limited" in r.text and len(calls) == 6


def _req(headers):
    return type("R", (), {"headers": headers, "client": type("C", (), {"host": "10.0.0.9"})()})()


def test_client_ip_header_is_trusted_only_with_the_proxy_secret(monkeypatch):
    from app import webrtc

    sent = {"x-vaani-proxy-secret": "s3cret", "x-vaani-client-ip": "1.2.3.4", "x-forwarded-for": "6.6.6.6"}
    assert webrtc.client_ip(_req(sent)) == "10.0.0.9"  # no BOT_PROXY_SECRET on the bot: the header proves nothing
    monkeypatch.setenv("BOT_PROXY_SECRET", "s3cret")
    assert webrtc.client_ip(_req(sent)) == "1.2.3.4"
    assert webrtc.client_ip(_req({**sent, "x-vaani-proxy-secret": "guess"})) == "10.0.0.9"
    assert webrtc.client_ip(_req({"x-vaani-client-ip": "1.2.3.4"})) == "10.0.0.9"
    assert webrtc.client_ip(_req({"x-forwarded-for": "6.6.6.6, 7.7.7.7"})) == "10.0.0.9"  # forged XFF is ignored


def test_offer_say_and_ice_key_on_the_proxied_visitor(web, monkeypatch):
    monkeypatch.setenv("BOT_PROXY_SECRET", "s3cret")
    monkeypatch.setenv("SAY_LIMIT_PER_HOUR", "1")
    monkeypatch.setenv("ICE_LIMIT_PER_HOUR", "1")
    web()
    import app.main as main

    importlib.reload(main)
    c = TestClient(main.app)
    as_ = lambda ip, secret="s3cret": {"x-vaani-proxy-secret": secret, "x-vaani-client-ip": ip}
    bad = {"text": "", "lang": "en", "voice": "male"}
    assert c.post("/api/say", json=bad, headers=as_("1.1.1.1")).status_code == 400
    assert c.post("/api/say", json=bad, headers=as_("1.1.1.1")).status_code == 429
    assert c.post("/api/say", json=bad, headers=as_("2.2.2.2")).status_code == 400  # another visitor has their own quota
    assert c.get("/api/ice", headers=as_("1.1.1.1")).status_code == 200
    assert c.get("/api/ice", headers=as_("1.1.1.1")).status_code == 429
    assert c.get("/api/ice", headers=as_("3.3.3.3", "wrong")).status_code == 200  # wrong secret: the shared socket-peer bucket
    assert c.get("/api/ice", headers=as_("4.4.4.4", "wrong")).status_code == 429  # a fresh forged address does not help


def test_concurrent_web_sessions_capped_and_released(web, monkeypatch):
    from app import webrtc

    r, calls = web()
    assert r.status_code == 200 and webrtc.active_sessions == 0  # the finished session gave its slot back
    monkeypatch.setattr(webrtc, "active_sessions", 3)
    r, calls = web()
    assert r.status_code == 429 and r.json()["reason"] == "busy" and len(calls) == 1


def test_web_session_respects_daily_spend_guard(web):
    from app import store

    for i in range(3):
        store.start_call(f"w{i}", "t", store.caller_hash("web:testclient"), "web")
    r, calls = web()
    assert r.status_code == 429 and r.json()["reason"] == "daily" and calls == []


def test_say_rate_limited(web, monkeypatch):
    monkeypatch.setenv("SAY_LIMIT_PER_HOUR", "2")
    web()  # reloads app.main with the bench on
    import app.main as main

    importlib.reload(main)
    c = TestClient(main.app)
    bad = {"text": "", "lang": "en", "voice": "male"}  # counted before validation, so no audio is rendered
    assert [c.post("/api/say", json=bad).status_code for _ in range(3)] == [400, 400, 429]


def test_guard_counts_an_unfinished_call_as_max_seconds(tmp_path):
    from app import guard, store

    db = str(tmp_path / "g.db")
    now = time.time()
    store.start_call("live", "t", store.caller_hash("+919800000009"), "0009", db, now - 5)  # never ended
    lim = guard.Limits(max_call_seconds=150, max_calls_per_caller_per_day=9, daily_minutes_cap=2)
    assert guard.check("+919800000001", lim, db, now) == (False, "daily_minutes_cap")


def test_anonymous_callers_not_limited_per_caller(tmp_path):
    from app import guard, store

    db = str(tmp_path / "a.db")
    now = time.time()
    for i in range(3):
        store.start_call(f"a{i}", "t", store.caller_hash("anonymous"), "", db, now - 10)
        store.end_call(f"a{i}", "answered", {}, path=db, now=now - 9)
    lim = guard.Limits(max_call_seconds=150, max_calls_per_caller_per_day=3, daily_minutes_cap=40)
    assert guard.check("anonymous", lim, db, now) == (True, "ok")


def test_caller_hash_is_hmac_and_salt_required(monkeypatch):
    import hashlib
    import hmac

    from app import store

    assert store.caller_hash("+91 98000 00001") == hmac.new(store.SALT.encode(), b"919800000001", hashlib.sha256).hexdigest()[:16]
    monkeypatch.setenv("APP_ENV", "")
    monkeypatch.setenv("CALLER_HASH_SALT", "")
    try:
        with pytest.raises(RuntimeError, match="CALLER_HASH_SALT"):
            importlib.reload(store)
    finally:
        monkeypatch.setenv("APP_ENV", "test")
        importlib.reload(store)


def test_empty_token_secret_refuses_calls_and_tokens(client, monkeypatch):
    from starlette.websockets import WebSocketDisconnect

    from app import plivo_xml

    monkeypatch.setenv("PLIVO_AUTH_TOKEN", "")
    monkeypatch.setenv("STREAM_TOKEN_SECRET", "")
    r = client.post("/answer", data={"To": "917911112222", "From": "919800000001", "CallUUID": "u"})
    assert "<Stream" not in r.text and "not in service" in r.text
    tok = plivo_xml.make_token("", "dr_shah_dental", "h", "0001", "u")
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect(f"/ws/{tok}"):
            pass
    assert e.value.code == 1008


def test_answer_refuses_when_a_provider_key_is_missing(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    r = client.post("/answer", data={"To": "917911112222", "From": "919800000001", "CallUUID": "u"})
    assert "<Stream" not in r.text and "not in service" in r.text and "<Hangup/>" in r.text


def test_dashboard_token_header_only_and_empty_rejects(client, monkeypatch):
    assert client.get("/api/calls?token=tok").status_code == 401
    assert client.get("/api/calls", headers={"x-dashboard-token": "tok"}).status_code == 401
    assert client.get("/api/calls", headers={"Authorization": "Bearer tok"}).status_code == 200
    monkeypatch.setenv("DASHBOARD_TOKEN", "")
    assert client.get("/api/calls", headers={"Authorization": "Bearer "}).status_code == 401
    assert client.get("/api/bookings").status_code == 401


def test_api_docs_off_unless_dev(client, monkeypatch):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404
    monkeypatch.setenv("APP_ENV", "dev")
    import app.main as main

    importlib.reload(main)
    assert TestClient(main.app).get("/openapi.json").status_code == 200


def test_hourly_limit_key_table_is_bounded_and_forgets_idle_keys():
    from app.webrtc import HourlyLimit

    lim = HourlyLimit(5)
    lim.max_keys = 2
    assert lim.allow("a", 1.0) and lim.allow("b", 2.0)
    assert not lim.allow("c", 3.0) and len(lim.hits) == 2  # full of live keys: a new one is refused, not stored
    assert lim.allow("a", 4.0)  # known keys still work
    assert lim.allow("c", 3700.0) and len(lim.hits) <= 2  # an hour later the idle keys are evicted


def test_web_sessions_have_their_own_daily_cap(tmp_path):
    from app import guard, store

    db = str(tmp_path / "w.db")
    now = time.time()
    for i in range(6):  # 6 browser minutes: over the phone cap, at the web cap
        store.start_call(f"web-{i}", "t", store.caller_hash(f"web:10.0.0.{i}"), "web", db, now - 70)
        store.end_call(f"web-{i}", "answered", {}, path=db, now=now - 10)
    lim = guard.Limits(max_call_seconds=150, max_calls_per_caller_per_day=9, daily_minutes_cap=5, daily_web_minutes_cap=6)
    assert guard.check("+919800000001", lim, db, now) == (True, "ok")
    assert guard.check("web:10.0.0.99", lim, db, now) == (False, "daily_minutes_cap")


def _fake_handler_app(web, monkeypatch, fail: bool):
    """The bench with Pipecat's handler swapped for a fake: one live pc_id, and new offers that run the callback then fail or answer."""
    from app import webrtc

    conns = []

    class Conn:
        async def disconnect(self):
            conns.append(self)

    class Handler:
        def __init__(self):
            self._pcs_map = {"live": object()}

        def update_ice_servers(self, servers=None):
            pass

        async def handle_web_request(self, request, webrtc_connection_callback):
            if request.pc_id not in self._pcs_map:
                await webrtc_connection_callback(Conn())
                if fail:
                    raise RuntimeError("SmallWebRTC connection produced no SDP answer")
            return {"sdp": "x", "type": "answer", "pc_id": request.pc_id or "new"}

    web()  # sets the bench env
    monkeypatch.setattr(webrtc, "SmallWebRTCRequestHandler", Handler)
    import app.main as main

    importlib.reload(main)
    c = TestClient(main.app, raise_server_exceptions=False)
    c.conns = conns  # connections the app closed
    return c


def test_renegotiation_of_a_live_session_skips_limits_guard_and_cap(web, monkeypatch):
    from app import guard, webrtc

    monkeypatch.setenv("OFFER_LIMIT_PER_HOUR", "0")
    c = _fake_handler_app(web, monkeypatch, fail=False)
    monkeypatch.setattr(guard, "check", lambda key: (False, "x"))
    monkeypatch.setattr(webrtc, "active_sessions", 3)
    assert c.post("/api/offer", json={"sdp": "s", "type": "offer", "pc_id": "live"}).status_code == 200
    assert webrtc.active_sessions == 3
    assert c.post("/api/offer", json={"sdp": "s", "type": "offer"}).status_code == 429  # a new session is still limited


def test_failed_offer_after_the_callback_gives_the_slot_back(web, monkeypatch):
    from app import webrtc

    c = _fake_handler_app(web, monkeypatch, fail=True)
    before = webrtc.active_sessions
    codes = [c.post("/api/offer", json={"sdp": "s", "type": "offer"}).status_code for _ in range(4)]
    assert codes == [500] * 4 and webrtc.active_sessions == before  # 4 failures past a cap of 3: none refused as busy


def test_failed_offer_closes_the_peer_connection_it_opened(web, monkeypatch):
    c = _fake_handler_app(web, monkeypatch, fail=True)
    assert c.post("/api/offer", json={"sdp": "s", "type": "offer"}).status_code == 500
    assert len(c.conns) == 1  # Pipecat's handler leaves it open (not in _pcs_map, no session), so the endpoint must close it


def test_good_offer_leaves_its_connection_open_for_the_session(web, monkeypatch):
    c = _fake_handler_app(web, monkeypatch, fail=False)
    assert c.post("/api/offer", json={"sdp": "s", "type": "offer"}).status_code == 200
    assert c.conns == []


def test_malformed_offer_closes_the_peer_connection_inside_the_real_handler(web, monkeypatch):
    from aiortc import RTCPeerConnection

    closed = []
    real_close = RTCPeerConnection.close

    async def spy(self):
        closed.append(self)
        await real_close(self)

    monkeypatch.setattr(RTCPeerConnection, "close", spy)
    import app.main as main  # the web fixture already set the bench env and mounted the real Pipecat handler

    r = TestClient(main.app, raise_server_exceptions=False).post("/api/offer", json={"sdp": "v=0\r\nm=audio\r\n", "type": "offer"})  # aiortc accepts the literal "garbage" (200), but rejects a broken media line
    assert r.status_code == 500 and len(closed) == 1  # initialize() failed before our callback ran

