import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "api.db"))
    monkeypatch.setenv("VALIDATE_PLIVO_SIGNATURE", "0")
    monkeypatch.setenv("DASHBOARD_TOKEN", "tok")
    monkeypatch.setenv("PLIVO_AUTH_TOKEN", "secret")
    monkeypatch.setenv("GROQ_API_KEY", "x")  # /answer refuses calls when provider keys are missing
    monkeypatch.setenv("SARVAM_API_KEY", "x")
    import importlib

    from app import store
    importlib.reload(store)
    import app.guard as guard
    importlib.reload(guard)
    import app.main as main
    importlib.reload(main)
    main.tenants = main.load_tenants("tenants.yaml")
    t = main.tenants["dr_shah_dental"]
    main.tenants["dr_shah_dental"] = type(t)(**{**t.__dict__, "numbers": ("917911112222",)})
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health").json()["ok"]


def test_unknown_number_gets_polite_refusal(client):
    r = client.post("/answer", data={"To": "910000000000", "From": "919800000001", "CallUUID": "u"})
    assert "<Hangup/>" in r.text and "<Stream" not in r.text


def test_known_number_gets_stream(client):
    r = client.post("/answer", data={"To": "917911112222", "From": "919800000001", "CallUUID": "u1"})
    assert "<Stream" in r.text and "wss://" in r.text and "/ws/" in r.text


def test_signature_required_when_enabled(client, monkeypatch):
    monkeypatch.setenv("VALIDATE_PLIVO_SIGNATURE", "1")
    r = client.post("/answer", data={"To": "917911112222", "From": "1", "CallUUID": "u"})
    assert r.status_code == 403


def test_ws_rejects_bad_token(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/not-a-token"):
            pass


def test_dashboard_needs_token(client):
    assert client.get("/api/calls").status_code == 401
    assert client.get("/api/calls", headers={"Authorization": "Bearer tok"}).status_code == 200
    assert client.get("/dashboard").status_code == 200  # the page holds no data; its API calls carry the token


def test_webrtc_routes_only_when_enabled(client, monkeypatch):
    assert client.post("/api/offer", json={}).status_code == 404
    monkeypatch.setenv("ENABLE_WEBRTC", "1")
    import importlib

    import app.main as main
    importlib.reload(main)
    paths = {r.path for r in main.app.routes}
    assert {"/api/offer", "/client"} <= paths


@pytest.fixture
def web(client, monkeypatch):
    """A client with the browser test bench on, and run_bot replaced by a recorder (no keys, no network)."""
    import asyncio
    import importlib

    from aiortc import RTCPeerConnection

    monkeypatch.setenv("ENABLE_WEBRTC", "1")
    monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.setenv("SARVAM_API_KEY", "x")
    import app.main as main
    importlib.reload(main)
    calls = []

    async def fake_run_bot(transport, call_id, tenant, caller_hash, caller_tail, sample_rate):
        calls.append(tenant.id)
        offer.langs.append(tenant.default_language)

    monkeypatch.setattr("app.bot.run_bot", fake_run_bot)

    async def make_offer():
        pc = RTCPeerConnection()
        pc.addTransceiver("audio")
        await pc.setLocalDescription(await pc.createOffer())
        sdp = pc.localDescription.sdp
        await pc.close()
        return sdp

    loop = asyncio.new_event_loop()  # not asyncio.run: that clears the global loop other tests rely on
    sdp = loop.run_until_complete(make_offer())
    loop.close()

    def offer(request_data=None):
        body = {"sdp": sdp, "type": "offer", **({"requestData": request_data} if request_data else {})}  # the key the real JS client sends
        return TestClient(main.app).post("/api/offer", json=body), calls

    offer.langs = []
    return offer


def test_browser_offer_runs_the_bot_for_the_chosen_tenant(web):
    r, calls = web({"tenant_id": "spice_route_cafe"})
    assert r.status_code == 200 and r.json()["sdp"]
    assert calls == ["spice_route_cafe"]


def test_browser_offer_defaults_to_the_first_tenant(web):
    r, calls = web()
    assert r.status_code == 200 and calls == ["dr_shah_dental"]


def test_browser_offer_runs_in_the_language_the_visitor_picked(web):
    for lang in ("hi", "en", "gu", "fr", None):  # an unknown one is ignored: the agent keeps its own
        assert web({"tenant_id": "dr_shah_dental", "lang": lang})[0].status_code == 200
    assert web.langs == ["hi", "en", "gu", "gu", "gu"]


def test_browser_offer_rejects_an_unknown_tenant(web):
    r, calls = web({"tenant_id": "nope"})
    assert r.status_code == 404 and calls == []


def test_browser_offer_names_the_missing_keys(web, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    r, calls = web()
    assert r.status_code == 503 and "GROQ_API_KEY" in r.json()["detail"] and calls == []


def test_say_returns_wav_and_rejects_bad_input(web):
    web()  # the fixture reloads app.main with ENABLE_WEBRTC=1
    import app.main as main
    c = TestClient(main.app)
    r = c.post("/api/say", json={"text": "Hello, your booking is confirmed.", "lang": "en", "voice": "female"})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav" and r.content[:4] == b"RIFF" and r.content[8:12] == b"WAVE"
    for bad in ({"text": "  ", "lang": "en", "voice": "male"}, {"text": "x" * 301, "lang": "en", "voice": "male"},
                {"text": "hi", "lang": "fr", "voice": "male"}, {"text": "hi", "lang": "en", "voice": "robot"}):
        assert c.post("/api/say", json=bad).status_code == 400


def test_health_gives_the_demo_number_only_when_set(client, monkeypatch):
    monkeypatch.delenv("DEMO_PHONE_NUMBER", raising=False)
    assert "phone" not in client.get("/health").json()
    monkeypatch.setenv("DEMO_PHONE_NUMBER", "+910000000000")
    assert client.get("/health").json()["phone"] == "+910000000000"
