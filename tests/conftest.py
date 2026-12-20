import os

import pytest

os.environ.setdefault("APP_ENV", "test")  # set before app.store is imported: outside dev/test it requires CALLER_HASH_SALT


@pytest.fixture(autouse=True)
def _no_provider_env_from_dotenv(monkeypatch):
    # Some tests reload app.main, which calls load_dotenv(): it never overrides a value that is already set,
    # so pinning the defaults here keeps the developer's real .env choices out of every test.
    monkeypatch.setenv("VOICE_PROVIDERS", "sarvam")
    for name in ("STT_PROVIDER", "TTS_PROVIDER", "LLM_PROVIDER", "PHONE_TTS", "KOYAL_VOICE_ID", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"):
        monkeypatch.setenv(name, "")
    for name, default in (("BOT_PROXY_SECRET", ""), ("OFFER_LIMIT_PER_HOUR", "6"), ("SAY_LIMIT_PER_HOUR", "60"), ("ICE_LIMIT_PER_HOUR", "60"), ("MAX_WEB_SESSIONS", "3"), ("MAX_CALLS_PER_CALLER_PER_DAY", "3"), ("DAILY_WEB_MINUTES_CAP", "20")):
        monkeypatch.setenv(name, default)  # the developer's local limits must not change what the tests assert
    for name in ("CF_TURN_KEY_ID", "CF_TURN_API_TOKEN"):
        monkeypatch.setenv(name, "")  # a filled .env must never make the tests call Cloudflare
    monkeypatch.setenv("ENABLE_WEBRTC", "0")
    monkeypatch.setenv("WARM_ON_START", "0")
