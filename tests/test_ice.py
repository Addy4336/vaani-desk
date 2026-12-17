"""Cloudflare TURN credentials for the bot and the browser (see docs/BOT-HOSTING.md changes 1-3). HTTP is mocked."""

import asyncio

import httpx
import pytest

from app import webrtc
from tests.test_api import client, web  # noqa: F401  (fixtures)

STUN = [{"urls": [webrtc.STUN_URL]}]
CF = [{"urls": ["stun:stun.cloudflare.com:3478"]}, {"urls": ["turn:turn.cloudflare.com:3478?transport=udp"], "username": "u", "credential": "c"}]


@pytest.fixture
def cf(monkeypatch):
    """Cloudflare configured; httpx talks to a mock that records requests and answers per `mode`."""
    monkeypatch.setenv("CF_TURN_KEY_ID", "key123")
    monkeypatch.setenv("CF_TURN_API_TOKEN", "tok")
    monkeypatch.setitem(webrtc._ice, "fresh_until", 0.0)
    seen, mode = [], {"fail": False}

    def answer(request):
        seen.append(request)
        return httpx.Response(500) if mode["fail"] else httpx.Response(201, json={"iceServers": CF})

    real = httpx.AsyncClient
    monkeypatch.setattr(webrtc.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(answer), **kw))
    return seen, mode


def test_unset_gives_public_stun_and_no_http(monkeypatch):
    monkeypatch.delenv("CF_TURN_KEY_ID", raising=False)
    monkeypatch.delenv("CF_TURN_API_TOKEN", raising=False)
    assert asyncio.run(webrtc.ice_servers()) == STUN


def test_credentials_come_from_cloudflare_and_are_cached(cf):
    seen, _ = cf
    assert asyncio.run(webrtc.ice_servers()) == CF
    assert asyncio.run(webrtc.ice_servers()) == CF
    assert len(seen) == 1
    r = seen[0]
    assert str(r.url) == "https://rtc.live.cloudflare.com/v1/turn/keys/key123/credentials/generate-ice-servers"
    assert r.headers["authorization"] == "Bearer tok" and b'"ttl":600' in r.content.replace(b" ", b"")


def test_refreshes_after_half_the_ttl(cf, monkeypatch):
    seen, _ = cf
    asyncio.run(webrtc.ice_servers())
    monkeypatch.setitem(webrtc._ice, "fresh_until", 0.0)
    asyncio.run(webrtc.ice_servers())
    assert len(seen) == 2


def test_cloudflare_failure_falls_back_to_stun_and_is_not_retried_at_once(cf):
    seen, mode = cf
    mode["fail"] = True
    assert asyncio.run(webrtc.ice_servers()) == STUN
    mode["fail"] = False
    assert asyncio.run(webrtc.ice_servers()) == STUN and len(seen) == 1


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
