"""Provider factory (Pipecat 1.12). VOICE_PROVIDERS picks the speech vendors; Groq is always the LLM.

sarvam (default): Gujarati/Hindi/English STT + TTS, paid from the small credit, for proof calls.
google: Cloud STT + Chirp 3 HD TTS on the free tier/signup credit, for the daily dev loop.
azure: Speech F0 free tier (5 h STT, 0.5M TTS chars a month), the free dev loop. gu-IN STT verified.
"""

import os

from pipecat.transcriptions.language import Language

from app.config import Tenant

SAMPLE_RATE = 8000  # Plivo audio streaming: mu-law 8 kHz mono (browser calls pass their own rate)

_TTS_LANG = {"gu": Language.GU_IN, "hi": Language.HI_IN, "en": Language.EN_IN}
_GOOGLE_VOICE = {"gu": "gu-IN-Chirp3-HD-Achernar", "hi": "hi-IN-Chirp3-HD-Achernar", "en": "en-IN-Chirp3-HD-Achernar"}
_AZURE_VOICE = {
    ("gu", "male"): "gu-IN-NiranjanNeural", ("gu", "female"): "gu-IN-DhwaniNeural",
    ("hi", "male"): "hi-IN-MadhurNeural", ("hi", "female"): "hi-IN-SwaraNeural",
    ("en", "male"): "en-IN-PrabhatNeural", ("en", "female"): "en-IN-NeerjaNeural",
}
PROVIDERS = ("sarvam", "google", "azure")


def provider() -> str:
    name = os.getenv("VOICE_PROVIDERS", "sarvam")
    if name not in PROVIDERS:
        raise ValueError(f"VOICE_PROVIDERS={name!r} is not valid; use one of: {', '.join(PROVIDERS)}")
    return name


def _override(var: str, allowed: str) -> str | None:
    """STT_PROVIDER / TTS_PROVIDER swap one half of the stack; a typo must fail, not fall back to a paid vendor."""
    value = os.getenv(var)
    if value and value != allowed:
        raise ValueError(f"{var}={value!r} is not valid; use {allowed} or leave it empty")
    return value or None


def stt_vendor() -> str:
    return _override("STT_PROVIDER", "deepgram") or provider()


def tts_vendor() -> str:
    return _override("TTS_PROVIDER", "tiny") or provider()


def llm_vendor() -> str:
    return _override("LLM_PROVIDER", "gemini") or "groq"


def _google_credentials() -> str:
    path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if not path:
        raise ValueError("VOICE_PROVIDERS=google needs GOOGLE_APPLICATION_CREDENTIALS pointing at a service-account JSON file")
    return path


def missing_env() -> list[str]:
    """Env vars a call needs but doesn't have, so a missing .env fails at connect time with names."""
    keys = {
        "sarvam": ["SARVAM_API_KEY"],
        "google": ["GOOGLE_APPLICATION_CREDENTIALS"],
        "azure": ["AZURE_SPEECH_KEY", "AZURE_SPEECH_REGION"],
        "deepgram": ["DEEPGRAM_API_KEY"],
        "tiny": [],
        "groq": ["GROQ_API_KEY"],
        "gemini": ["GEMINI_API_KEY"],
    }
    need = [*keys[llm_vendor()], *keys[stt_vendor()], *keys[tts_vendor()]]  # only the vendors actually in use
    return list(dict.fromkeys(k for k in need if not os.getenv(k)))


def preload(tenants) -> None:
    """Import and build everything a call uses once at startup, so no caller waits for it. Builds are local: no request, no cost."""
    first = next(iter(tenants.values()))
    build_llm("warm-up")
    build_stt(first)  # Tiny TTS is warmed separately in main; Koyal is a plain HTTP client


def build_stt(tenant: Tenant):
    if stt_vendor() == "deepgram":  # speech-to-text only; VOICE_PROVIDERS and TTS_PROVIDER stay as set
        from pipecat.services.deepgram.stt import DeepgramSTTService

        # One fixed language per business, on purpose. Measured on streamed clips (Dec 2026): language=multi writes Gujarati words
        # in Telugu letters, while language=gu is exact on Gujarati and degrades readably on the others (Hindi comes out as
        # Hindi in Gujarati letters, English mostly stays English). The LLM judges the caller's language by the words, not the script.
        return DeepgramSTTService(
            api_key=os.environ["DEEPGRAM_API_KEY"],
            settings=DeepgramSTTService.Settings(
                model=os.getenv("DEEPGRAM_STT_MODEL", "nova-3"),
                language=tenant.default_language,
                interim_results=True,
                punctuate=True,
            ),
        )
    if provider() == "azure":
        from pipecat.services.azure.stt import AzureSTTService

        # shortcut: one fixed language (gu-IN), no auto-detect of Hindi/English mid-call; use Sarvam for that.
        return AzureSTTService(
            api_key=os.environ["AZURE_SPEECH_KEY"],
            region=os.environ["AZURE_SPEECH_REGION"],
            settings=AzureSTTService.Settings(language=Language.GU_IN),
        )
    if provider() == "google":
        from pipecat.services.google.stt import GoogleSTTService

        # shortcut: gu/hi/en are listed together and the model name is unverified for gu-IN
        # streaming, check with one live call and set GOOGLE_STT_MODEL if Google rejects it.
        return GoogleSTTService(
            credentials_path=_google_credentials(),
            settings=GoogleSTTService.Settings(
                languages=[Language.GU_IN, Language.HI_IN, Language.EN_IN],
                model=os.getenv("GOOGLE_STT_MODEL", "chirp_3"),
            ),
        )
    from pipecat.services.sarvam.stt import SarvamSTTService

    # saaras:v3 defaults to language "unknown" = automatic detection, which is what we need for
    # callers who switch between Gujarati, Hindi and English inside one call.
    return SarvamSTTService(api_key=os.environ["SARVAM_API_KEY"], settings=SarvamSTTService.Settings(model="saaras:v3"))


LLM_HEDGE_SECONDS = 1.0  # how long Gemini gets before Groq is asked too


def _groq_kwargs(system_prompt: str) -> dict:
    from pipecat.services.groq.llm import GroqLLMService

    return dict(
        api_key=os.environ["GROQ_API_KEY"],
        settings=GroqLLMService.Settings(
            model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            reasoning_effort=os.getenv("GROQ_REASONING_EFFORT", "low"),
            system_instruction=system_prompt,
        ),
    )


def build_llm(system_prompt: str):
    """Every choice goes through HedgedLLMService, which applies the reply rules (app/reply_guard.py)."""
    from app.hedged_llm import HedgedLLMService
    from pipecat.services.groq.llm import GroqLLMService

    if llm_vendor() == "gemini":
        # Gemini writes the better Gujarati and has the bigger free quota; Groq (open-weight gpt-oss) answers when Gemini
        # is slow or down. Groq's free tier is too small to lead: about 8000 tokens a minute and 100 requests a day.
        return HedgedLLMService(
            backup=GroqLLMService(**_groq_kwargs(system_prompt)) if os.getenv("GROQ_API_KEY") else None,
            hedge_after=LLM_HEDGE_SECONDS,
            api_key=os.environ["GEMINI_API_KEY"],
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            settings=HedgedLLMService.Settings(
                model=os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
                system_instruction=system_prompt,
                extra={"reasoning_effort": "minimal"},
            ),
        )
    return HedgedLLMService(
        backup=None,
        hedge_after=0,
        api_key=os.environ["GROQ_API_KEY"],
        base_url="https://api.groq.com/openai/v1",
        settings=HedgedLLMService.Settings(
            model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            system_instruction=system_prompt,
            extra={"reasoning_effort": os.getenv("GROQ_REASONING_EFFORT", "low")},
        ),
    )


def build_tts(tenant: Tenant, sample_rate: int = SAMPLE_RATE, phone: bool = False):
    lang = tenant.default_language
    if phone and _override("PHONE_TTS", "koyal"):  # Plivo's Koyal voice, paid per character: phone calls only, never the browser bench
        from app.koyal_tts import KoyalTTSService

        return KoyalTTSService(lang=lang, voice=tenant.voice, auth_id=os.environ["PLIVO_AUTH_ID"], auth_token=os.environ["PLIVO_AUTH_TOKEN"], sample_rate=sample_rate)
    if tts_vendor() == "tiny":  # open-source voice, any STT provider; tenant.voice picks male/female
        from app.tiny_tts import TinyTTSService

        return TinyTTSService(lang=lang, voice=tenant.voice, sample_rate=sample_rate)
    if provider() == "azure":
        from pipecat.services.azure.tts import AzureTTSService

        return AzureTTSService(
            api_key=os.environ["AZURE_SPEECH_KEY"],
            region=os.environ["AZURE_SPEECH_REGION"],
            sample_rate=sample_rate,
            settings=AzureTTSService.Settings(voice=_AZURE_VOICE[lang, tenant.voice], language=_TTS_LANG[lang]),
        )
    if provider() == "google":
        from pipecat.services.google.tts import GoogleTTSService

        return GoogleTTSService(
            credentials_path=_google_credentials(),
            sample_rate=sample_rate,
            settings=GoogleTTSService.Settings(voice=_GOOGLE_VOICE[lang], language=_TTS_LANG[lang]),
        )
    from pipecat.services.sarvam.tts import SarvamTTSService

    return SarvamTTSService(
        api_key=os.environ["SARVAM_API_KEY"],
        sample_rate=sample_rate,
        settings=SarvamTTSService.Settings(
            model="bulbul:v3",
            voice=os.getenv("SARVAM_VOICE", "priya"),
            language=_TTS_LANG[lang],
        ),
    )
