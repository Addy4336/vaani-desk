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


def test_offer_uses_forwarded_ip_only_when_proxy_trusted(web, monkeypatch):
    from app import webrtc

    req = type("R", (), {"headers": {"x-forwarded-for": "1.2.3.4, 10.0.0.1"}, "client": type("C", (), {"host": "10.0.0.9"})()})()
    assert webrtc.client_ip(req) == "10.0.0.9"
    monkeypatch.setenv("TRUST_PROXY", "1")
    assert webrtc.client_ip(req) == "1.2.3.4"


def test_concurrent_web_sessions_capped_and_released(web, monkeypatch):
    from app import webrtc

    r, calls = web()
    assert r.status_code == 200 and webrtc.active_sessions == 0  # the finished session gave its slot back
    monkeypatch.setattr(webrtc, "active_sessions", 3)
    r, calls = web()
    assert r.status_code == 429 and "busy" in r.text and len(calls) == 1


def test_web_session_respects_daily_spend_guard(web):
    from app import store

    for i in range(3):
        store.start_call(f"w{i}", "t", store.caller_hash("web:testclient"), "web")
    r, calls = web()
    assert r.status_code == 429 and calls == []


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
