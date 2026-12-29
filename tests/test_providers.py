"""VOICE_PROVIDERS picks which speech vendors a call uses. Built, never called: no keys, no network."""

import asyncio

import pytest

from app import services
from app.config import load_tenants

TENANT = load_tenants("tenants.yaml")["dr_shah_dental"]


def test_sarvam_is_the_default(monkeypatch):
    monkeypatch.delenv("VOICE_PROVIDERS", raising=False)
    monkeypatch.setenv("SARVAM_API_KEY", "x")
    assert type(services.build_stt(TENANT)).__name__ == "SarvamSTTService"
    assert type(services.build_tts(TENANT, 8000)).__name__ == "SarvamTTSService"


def test_unknown_provider_is_refused_with_the_valid_names(monkeypatch):
    monkeypatch.setenv("VOICE_PROVIDERS", "nope")
    with pytest.raises(ValueError, match="VOICE_PROVIDERS.*sarvam.*google"):
        services.build_stt(TENANT)
    with pytest.raises(ValueError, match="VOICE_PROVIDERS"):
        services.build_tts(TENANT, 8000)


def test_google_without_credentials_is_refused(monkeypatch):
    monkeypatch.setenv("VOICE_PROVIDERS", "google")
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    with pytest.raises(ValueError, match="GOOGLE_APPLICATION_CREDENTIALS"):
        services.build_stt(TENANT)


def test_google_is_selected_with_a_credentials_file(monkeypatch, tmp_path):
    import json

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    pem = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    creds = tmp_path / "sa.json"
    creds.write_text(json.dumps({
        "type": "service_account", "project_id": "p", "private_key_id": "k", "private_key": pem,
        "client_email": "t@p.iam.gserviceaccount.com", "client_id": "1",
        "token_uri": "https://oauth2.googleapis.com/token",
    }))
    monkeypatch.setenv("VOICE_PROVIDERS", "google")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", str(creds))
    assert type(services.build_stt(TENANT)).__name__ == "GoogleSTTService"
    assert type(services.build_tts(TENANT, 16000)).__name__ == "GoogleTTSService"


def test_azure_is_selected_and_reports_missing_env(monkeypatch):
    monkeypatch.setenv("VOICE_PROVIDERS", "azure")
    monkeypatch.delenv("AZURE_SPEECH_KEY", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "x")
    assert "AZURE_SPEECH_KEY" in services.missing_env()
    monkeypatch.setenv("AZURE_SPEECH_KEY", "x")
    monkeypatch.setenv("AZURE_SPEECH_REGION", "southeastasia")
    assert services.missing_env() == []
    assert type(services.build_stt(TENANT)).__name__ == "AzureSTTService"
    assert type(services.build_tts(TENANT, 16000)).__name__ == "AzureTTSService"


def test_tiny_tts_voice_comes_from_the_tenant_and_makes_audio(monkeypatch):
    from dataclasses import replace

    from pipecat.frames.frames import TTSAudioRawFrame

    monkeypatch.setenv("TTS_PROVIDER", "tiny")
    for voice in ("male", "female"):
        tts = services.build_tts(replace(TENANT, voice=voice), 16000)
        assert type(tts).__name__ == "TinyTTSService" and tts._settings.voice == voice

    tts._sample_rate = 16000  # a pipeline sets this from StartFrame

    async def frames():
        return [f async for f in tts.run_tts("નમસ્તે", "ctx")]

    loop = asyncio.new_event_loop()  # not asyncio.run: it would close the global loop later tests rely on
    try:
        assert any(isinstance(f, TTSAudioRawFrame) for f in loop.run_until_complete(frames()))
    finally:
        loop.close()


def test_tenant_voice_must_be_male_or_female(tmp_path):
    p = tmp_path / "t.yaml"
    p.write_text("tenants:\n  - {id: x, name: X, voice: robot}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="voice"):
        load_tenants(p)


def test_deepgram_stt_override_uses_the_tenant_language(monkeypatch):
    monkeypatch.setenv("STT_PROVIDER", "deepgram")
    monkeypatch.setenv("VOICE_PROVIDERS", "sarvam")
    monkeypatch.setenv("SARVAM_API_KEY", "x")
    monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.delenv("DEEPGRAM_API_KEY", raising=False)
    assert "DEEPGRAM_API_KEY" in services.missing_env()
    monkeypatch.setenv("DEEPGRAM_API_KEY", "x")
    stt = services.build_stt(TENANT)
    assert type(stt).__name__ == "DeepgramSTTService"
    assert stt._settings.model == "nova-3" and "gu" in str(stt._settings.language).lower()  # not "multi": it garbles Gujarati when streamed


def test_only_the_vendors_in_use_need_keys(monkeypatch):
    monkeypatch.setenv("STT_PROVIDER", "deepgram")
    monkeypatch.setenv("TTS_PROVIDER", "tiny")
    monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)  # default VOICE_PROVIDERS=sarvam, but nothing uses it
    monkeypatch.delenv("DEEPGRAM_API_KEY", raising=False)
    assert services.missing_env() == ["DEEPGRAM_API_KEY"]


@pytest.mark.parametrize("var", ["STT_PROVIDER", "TTS_PROVIDER"])
def test_a_typo_in_a_provider_override_is_refused(monkeypatch, var):
    monkeypatch.setenv(var, "Deepgram")
    with pytest.raises(ValueError, match=var):
        services.missing_env()


def test_tiny_models_for_two_languages_keep_their_own_code(monkeypatch):
    from dataclasses import replace

    monkeypatch.setenv("TTS_PROVIDER", "tiny")
    gu = services.build_tts(replace(TENANT, default_language="gu"), 16000)
    hi = services.build_tts(replace(TENANT, default_language="hi"), 16000)
    file = lambda t: type(t).__init__.__code__.co_filename  # inspect.getfile would look the module up by name
    assert "gujarati" in file(gu._tts) and "hindi" in file(hi._tts)
    assert services.build_tts(TENANT, 16000)._tts is gu._tts  # loaded once, not per call
    assert len(gu._tts.synthesize("નમસ્તે")) and len(hi._tts.synthesize("नमस्ते"))


def test_tiny_tts_drops_characters_the_model_cannot_speak():
    from app.tiny_tts import _DIRECTIONS, _SPEAKABLE

    assert _SPEAKABLE.sub("", "આદિત્ય صاحب, ₹500 નમસ્તે 你好!") == "આદિત્ય , ₹500 નમસ્તે !"
    assert _DIRECTIONS.sub("", "કયા સર્વિસ? (Waiting for reply)(Waiting) *pause* [x]").strip() == "કયા સર્વિસ?"


def test_gemini_llm_is_opt_in_and_needs_its_own_key(monkeypatch):
    for k in ("GROQ_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("SARVAM_API_KEY", "x")
    assert "GROQ_API_KEY" in services.missing_env() and "GEMINI_API_KEY" not in services.missing_env()
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    assert "GEMINI_API_KEY" in services.missing_env() and "GROQ_API_KEY" not in services.missing_env()
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    assert type(services.build_llm("hi")).__name__ == "HedgedLLMService"  # every model goes through the reply rules
    monkeypatch.setenv("LLM_PROVIDER", "gemni")
    with pytest.raises(ValueError, match="LLM_PROVIDER"):
        services.missing_env()


def _collect(gen):
    async def run():
        return [f async for f in gen]

    loop = asyncio.new_event_loop()  # not asyncio.run: that clears the global loop other tests rely on (see test_api)
    try:
        return loop.run_until_complete(run())
    finally:
        loop.close()


def test_koyal_is_phone_only_opt_in_and_covers_every_voice(monkeypatch):
    t = load_tenants("tenants.yaml")["dr_shah_dental"]
    monkeypatch.setenv("PLIVO_AUTH_ID", "id")
    monkeypatch.setenv("PLIVO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("TTS_PROVIDER", "tiny")
    monkeypatch.setenv("PHONE_TTS", "koyal")
    assert type(services.build_tts(t, 16000)).__name__ == "TinyTTSService"  # browser bench never uses the paid voice
    assert type(services.build_tts(t, 8000, phone=True)).__name__ == "KoyalTTSService"
    monkeypatch.setenv("PHONE_TTS", "")
    assert type(services.build_tts(t, 8000, phone=True)).__name__ == "TinyTTSService"  # opt-in: off by default
    monkeypatch.setenv("PHONE_TTS", "koyel")
    with pytest.raises(ValueError, match="PHONE_TTS"):
        services.build_tts(t, 8000, phone=True)


def test_a_female_gujarati_agent_gets_the_male_koyal_voice(monkeypatch):
    from app import koyal_tts

    monkeypatch.delenv("KOYAL_VOICE_ID", raising=False)
    assert koyal_tts.voice_id("gu", "female") == koyal_tts.voice_id("gu", "male")  # no female Gujarati: the call still starts


def test_koyal_sends_cleaned_text_and_counts_characters():

    import httpx
    from app.koyal_tts import KoyalTTSService

    seen = {}

    def handler(request):
        seen["body"] = __import__("json").loads(request.content)
        return httpx.Response(200, content=b"\x00\x01" * 24000)

    svc = KoyalTTSService(lang="gu", voice="male", auth_id="id", auth_token="tok", sample_rate=8000,
                          client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    svc._sample_rate = 8000  # a pipeline sets this at start
    frames = _collect(svc.run_tts("નમસ્તે (Waiting for reply)", "ctx"))
    assert seen["body"]["text"] == "નમસ્તે" and seen["body"]["language"] == "gu"
    assert seen["body"]["output_format"]["encoding"] == "pcm_s16le" and svc._chars == len("નમસ્તે")
    audio = [f for f in frames if type(f).__name__ == "TTSAudioRawFrame"]
    assert audio and audio[0].sample_rate == 8000 and not any(type(f).__name__ == "ErrorFrame" for f in frames)


def test_koyal_turns_a_refused_request_into_an_error_frame():

    import httpx
    from app.koyal_tts import KoyalTTSService
    from pipecat.frames.frames import ErrorFrame

    svc = KoyalTTSService(lang="gu", voice="male", auth_id="id", auth_token="tok", sample_rate=8000,
                          client=httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(402, json={"code": "insufficient_credit"}))))
    svc._sample_rate = 8000
    frames = _collect(svc.run_tts("નમસ્તે", "ctx"))
    assert any(isinstance(f, ErrorFrame) and "402" in f.error for f in frames)


def test_koyal_speaks_each_reply_in_the_voice_of_its_script(monkeypatch):
    import httpx
    from app.koyal_tts import VOICE_IDS, KoyalTTSService

    seen = []

    def handler(request):
        seen.append(__import__("json").loads(request.content))
        return httpx.Response(200, content=b"\x00\x01" * 24000)

    def say(gender, text):
        svc = KoyalTTSService(lang="gu", voice=gender, auth_id="id", auth_token="tok", sample_rate=8000,
                              client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        svc._sample_rate = 8000
        _collect(svc.run_tts(text, "ctx"))
        return seen[-1]

    assert say("male", "નમસ્તે")["voice_id"] == VOICE_IDS["gu", "male"]
    hi, en = say("male", "नमस्ते, कल शाम पाँच बजे"), say("male", "Tomorrow at five")
    assert (hi["voice_id"], hi["language"]) == (VOICE_IDS["hi", "male"], "hi")
    assert (en["voice_id"], en["language"]) == (VOICE_IDS["en", "male"], "en-IN")  # Plivo rejects a bare "en"


def test_tiny_tts_speaks_each_reply_with_the_model_of_its_script(monkeypatch):
    from app import tiny_tts

    monkeypatch.setenv("TTS_PROVIDER", "tiny")
    gu = services.build_tts(TENANT, 16000)
    used = []
    real = tiny_tts._render
    monkeypatch.setattr(tiny_tts, "_render", lambda tts, voice, text: used.append(tts) or real(tts, voice, text))
    gu._sample_rate = 16000
    _collect(gu.run_tts("નમસ્તે", "c"))
    _collect(gu.run_tts("नमस्ते", "c"))
    _collect(gu.run_tts("Hello there", "c"))  # no English model installed here: the default voice reads it
    assert used[0] is gu._tts and used[1] is not gu._tts and "hindi" in type(used[1]).__init__.__code__.co_filename
    if tiny_tts.available("en"):
        assert used[2] is not gu._tts and "english" in type(used[2]).__init__.__code__.co_filename
    else:
        assert used[2] is gu._tts
