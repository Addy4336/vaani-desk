"""Cloudflare TURN credentials for the bot and the browser (see docs/BOT-HOSTING.md changes 1-3). HTTP is mocked."""

import asyncio
import time

import httpx
import pytest

from app import webrtc
from tests.test_api import client, web  # noqa: F401  (fixtures)

STUN = [{"urls": [webrtc.STUN_URL]}]
CF = [{"urls": ["stun:stun.cloudflare.com:3478"]}, {"urls": ["turn:turn.cloudflare.com:3478?transport=udp"], "username": "u", "credential": "c"}]


def run(coro):
    """asyncio.run clears the global event loop, which later tests (Google's services) still need; use a private loop."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@pytest.fixture
def cf(monkeypatch):
    """Cloudflare configured; httpx talks to a mock that records requests and answers per `mode`."""
    monkeypatch.setenv("CF_TURN_KEY_ID", "key123")
    monkeypatch.setenv("CF_TURN_API_TOKEN", "tok")
    monkeypatch.setitem(webrtc._ice, "fresh_until", 0.0)
    monkeypatch.setattr(webrtc, "_ice_lock", asyncio.Lock())  # a lock that waited once is bound to that test's loop
    seen, mode = [], {"fail": False, "servers": CF}

    async def answer(request):
        seen.append(request)
        await asyncio.sleep(0)  # a real network call yields, letting a concurrent caller run
        return httpx.Response(500) if mode["fail"] else httpx.Response(201, json={"iceServers": mode["servers"]})

    real = httpx.AsyncClient
    monkeypatch.setattr(webrtc.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(answer), **kw))
    return seen, mode


def test_unset_gives_public_stun_and_no_http(monkeypatch):
    monkeypatch.delenv("CF_TURN_KEY_ID", raising=False)
    monkeypatch.delenv("CF_TURN_API_TOKEN", raising=False)
    assert run(webrtc.ice_servers()) == STUN


def test_credentials_come_from_cloudflare_and_are_cached(cf):
    seen, _ = cf
    assert run(webrtc.ice_servers()) == CF
    assert run(webrtc.ice_servers()) == CF
    assert len(seen) == 1
    r = seen[0]
    assert str(r.url) == "https://rtc.live.cloudflare.com/v1/turn/keys/key123/credentials/generate-ice-servers"
    assert r.headers["authorization"] == "Bearer tok" and b'"ttl":600' in r.content.replace(b" ", b"")


def test_refreshes_after_half_the_ttl(cf, monkeypatch):
    seen, _ = cf
    before = time.monotonic()
    run(webrtc.ice_servers())
    assert before + webrtc.ICE_TTL / 2 <= webrtc._ice["fresh_until"] <= time.monotonic() + webrtc.ICE_TTL / 2
    monkeypatch.setitem(webrtc._ice, "fresh_until", time.monotonic() - 1)  # half the TTL has passed
    run(webrtc.ice_servers())
    assert len(seen) == 2


def test_cloudflare_failure_waits_30_seconds_before_retrying(cf):
    _, mode = cf
    mode["fail"] = True
    before = time.monotonic()
    run(webrtc.ice_servers())
    assert before + 30 <= webrtc._ice["fresh_until"] <= time.monotonic() + 30


def test_concurrent_stale_reads_make_one_cloudflare_call(cf):
    seen, _ = cf

    async def both():
        return await asyncio.gather(webrtc.ice_servers(), webrtc.ice_servers())

    assert run(both()) == [CF, CF] and len(seen) == 1


def test_unknown_cloudflare_fields_are_dropped_so_the_offer_still_works(web, cf):
    _, mode = cf
    mode["servers"] = [{**CF[1], "credentialType": "password", "expiresAt": 1}]
    r, _ = web()
    assert r.status_code == 200
    assert run(webrtc.ice_servers()) == [CF[1]]


def test_cloudflare_failure_falls_back_to_stun_and_is_not_retried_at_once(cf):
    seen, mode = cf
    mode["fail"] = True
    assert run(webrtc.ice_servers()) == STUN
    mode["fail"] = False
    assert run(webrtc.ice_servers()) == STUN and len(seen) == 1


def test_ice_endpoint_serves_servers_and_rate_limits(web, cf, monkeypatch):
    monkeypatch.setenv("ICE_LIMIT_PER_HOUR", "2")
    import importlib

    import app.main as main
    from fastapi.testclient import TestClient

    importlib.reload(main)  # the limit is read when the routes are mounted
    c = TestClient(main.app)
    r = c.get("/api/ice")
    assert r.status_code == 200 and r.json() == {"iceServers": CF}
    assert c.get("/api/ice").status_code == 200
    r = c.get("/api/ice")
    assert r.status_code == 429 and r.json()["reason"] == "rate"


def test_offer_gives_the_handler_the_turn_servers(web, cf, monkeypatch):
    from pipecat.transports.smallwebrtc.request_handler import SmallWebRTCRequestHandler

    got = []
    real = SmallWebRTCRequestHandler.update_ice_servers
    monkeypatch.setattr(SmallWebRTCRequestHandler, "update_ice_servers", lambda self, s=None: (got.append(s), real(self, s))[1])
    r, _ = web()
    assert r.status_code == 200
    assert [s.urls for s in got[-1]] == [CF[0]["urls"], CF[1]["urls"]] and got[-1][1].username == "u" and got[-1][1].credential == "c"


def test_session_cap_holds_while_the_ice_fetch_yields(web, monkeypatch):
    """Offers that all wait on the ICE fetch must not all pass the busy check: only MAX_WEB_SESSIONS start."""
    from tests.test_security import _fake_handler_app

    monkeypatch.setenv("MAX_WEB_SESSIONS", "1")
    _fake_handler_app(web, monkeypatch, fail=False)
    import app.main as main

    waiting, started = [], []

    async def scenario():
        gate, release = asyncio.Event(), asyncio.Event()

        async def slow_ice():
            waiting.append(1)
            await gate.wait()
            return STUN

        async def hold(connection, tenant, key):
            started.append(1)
            await release.wait()

        monkeypatch.setattr(webrtc, "ice_servers", slow_ice)
        monkeypatch.setattr(webrtc, "run_web", hold)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://t") as c:
            posts = [asyncio.create_task(c.post("/api/offer", json={"sdp": "s", "type": "offer"})) for _ in range(3)]
            for _ in range(500):
                if len(waiting) == 3:
                    break
                await asyncio.sleep(0.01)
            gate.set()
            for _ in range(500):  # every offer has either started a session or been refused
                if len(started) + sum(p.done() for p in posts) >= 3:
                    break
                await asyncio.sleep(0.01)
            busy = sum(p.done() and p.result().status_code == 429 for p in posts)
            release.set()
            await asyncio.gather(*posts)
            return busy

    assert run(scenario()) == 2 and len(started) == 1
    assert webrtc.active_sessions == 0


@pytest.mark.parametrize("bad", [
    [{"urls": ["turn:t.example:3478"]}],                                  # TURN without credentials
    [{"urls": ["http://t.example"], "username": "u", "credential": "c"}],  # not an ICE scheme
    [{"urls": []}],
])
def test_malformed_cloudflare_servers_fall_back_to_stun(cf, bad):
    _, mode = cf
    mode["servers"] = bad
    assert run(webrtc.ice_servers()) == STUN


def test_blank_limit_values_use_the_defaults(monkeypatch):
    # .env.example ships these blank, and load_dotenv makes a blank "" not unset
    monkeypatch.setenv("ICE_LIMIT_PER_HOUR", "")
    assert webrtc._int_env("ICE_LIMIT_PER_HOUR", 60) == 60
    monkeypatch.setenv("ICE_LIMIT_PER_HOUR", "5")
    assert webrtc._int_env("ICE_LIMIT_PER_HOUR", 60) == 5
