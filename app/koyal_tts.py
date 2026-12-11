"""Pipecat TTS service for Plivo's Koyal voices, over Plivo's HTTP stream API (Pipecat 1.12 has no Plivo TTS).

Phone calls only, opt-in with PHONE_TTS=koyal. Billed by Plivo from the same credit as the call:
about Rs 0.65 per 1,000 characters (Plivo launch post, 18 Nov 2026; confirm on the usage page).
Docs: https://www.plivo.com/docs/models/text-to-speech/api/stream
"""

import os
from collections.abc import AsyncGenerator

import httpx
from loguru import logger

from app.lang import dominant
from app.tiny_tts import _DIRECTIONS
from pipecat.frames.frames import ErrorFrame, Frame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService

API = "https://api.plivo.com/v1/Account/{auth_id}/TTS/"
RATE_PER_1K_CHARS = 0.65  # Rs
# Plivo's Gujarati voices are both male (`plivo tts voices --language gu`, Dec 2026), so there is no female Gujarati.
# Chosen by ear: Gujarati Hiren, Hindi Aman, English Prerna. Ritika (Hindi, female) was not picked.
VOICE_IDS = {
    ("gu", "male"): "xHCIssLpg7mFHuxJAl5D",  # Hiren; Nirav is 9ZCJ1Lca7nXQprCrubMG (KOYAL_VOICE_ID overrides)
    ("hi", "male"): "OmziUEKO4d83QuGMo3bP", ("hi", "female"): "Hiqcy02wuf8a4sCMcdNO",  # Aman, Ritika
    # English is Prerna (female) for both genders, the owner's pick by ear: a male business sounds like a woman in English. Karan (male) is 34AUgJTl9p1TLO99Mc7E.
    ("en", "male"): "3gVUACYdS3ibtu8qPruB", ("en", "female"): "3gVUACYdS3ibtu8qPruB",  # Prerna (en-IN)
}
_API_LANG = {"gu": "gu", "hi": "hi", "en": "en-IN"}  # Plivo rejects a bare "en" (error 8100)
_OUTPUT_RATE = 24000  # Plivo resamples server-side; Pipecat resamples to the pipeline rate


def voice_id(lang: str, voice: str) -> str:
    if override := os.getenv("KOYAL_VOICE_ID"):
        return override
    if (lang, voice) not in VOICE_IDS:
        raise ValueError(f"Koyal has no {voice} {lang} voice wired; use PHONE_TTS unset (Tiny) or add one to VOICE_IDS")
    return VOICE_IDS[lang, voice]


class KoyalTTSService(TTSService):
    Settings = TTSSettings
    _settings: Settings

    def __init__(self, *, lang: str, voice: str, auth_id: str, auth_token: str, client: httpx.AsyncClient | None = None, **kwargs):
        super().__init__(push_start_frame=True, push_stop_frame=True, settings=self.Settings(model=None, voice=voice_id(lang, voice), language=None), **kwargs)
        self._lang, self._gender = lang, voice
        self._url = API.format(auth_id=auth_id)
        self._client = client or httpx.AsyncClient(auth=(auth_id, auth_token), timeout=30)
        self._chars = 0

    def can_generate_metrics(self) -> bool:
        return True

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        text = _DIRECTIONS.sub("", text).strip()
        if not text:
            return
        self._chars += len(text)
        lang = dominant(text, self._lang)  # each reply is spoken by the voice of the language it is written in
        voice = self._settings.voice if lang == self._lang else VOICE_IDS.get((lang, self._gender))
        if voice is None:  # no voice of this gender in that language: the default voice reads it
            lang, voice = self._lang, self._settings.voice
        body = {"voice_id": voice, "text": text, "language": _API_LANG[lang],
                "output_format": {"container": "raw", "encoding": "pcm_s16le", "sample_rate": _OUTPUT_RATE}}
        try:
            await self.start_tts_usage_metrics(text)
            async with self._client.stream("POST", self._url, json=body) as r:
                if r.status_code != 200:  # the body is Plivo's JSON error (code, message), never the caller's text
                    yield ErrorFrame(error=f"Koyal refused the request: {r.status_code} {(await r.aread())[:200]!r}")
                    return
                async for frame in self._stream_audio_frames_from_iterator(r.aiter_bytes(), in_sample_rate=_OUTPUT_RATE, context_id=context_id):
                    await self.stop_ttfb_metrics()
                    yield frame
        except Exception as e:
            logger.error(f"{self} exception: {e}")
            yield ErrorFrame(error=f"Koyal TTS failed: {e}")
        finally:
            await self.stop_ttfb_metrics()

    async def stop(self, frame):
        logger.info(f"koyal characters this call: {self._chars} (about Rs {self._chars * RATE_PER_1K_CHARS / 1000:.2f})")
        await self._client.aclose()
        await super().stop(frame)

    async def cancel(self, frame):
        await self._client.aclose()
        await super().cancel(frame)
