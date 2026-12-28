"""Pipecat TTS service for the open-source Indic Tiny TTS models (CC-BY-4.0, ONNX, CPU, no account or quota).

Models: https://huggingface.co/sulabhkatiyar/indic-tiny-tts-gujarati (and -hindi, -english), trained on AI4Bharat
Rasa (CC-BY-4.0). Credit both when you show or ship this. Put each model in data/models/indic-tiny-tts-<language>/.
"""

import asyncio
import functools
import io
import re
import sys
import wave
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soxr
from loguru import logger

from app.lang import dominant
from pipecat.frames.frames import ErrorFrame, Frame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService

MODEL_ROOT = Path(__file__).resolve().parent.parent / "data" / "models"
LANG_DIR = {"gu": "gujarati", "hi": "hindi", "en": "english"}
VOICES = ("male", "female")
_DIRECTIONS = re.compile(r"\([^)]*\)|\[[^\]]*\]|\*[^*]*\*")  # "(Waiting for reply)": the LLM sometimes writes stage directions, which would be read aloud
_SPEAKABLE = re.compile(r"[^ऀ-ॿ઀-૿ -~₹]")  # Devanagari, Gujarati, ASCII, rupee: the LLM sometimes slips in Arabic or CJK

@dataclass
class TinyTTSSettings(TTSSettings):
    pass


def model_dir(lang: str) -> Path:
    path = MODEL_ROOT / f"indic-tiny-tts-{LANG_DIR[lang]}"
    if not (path / "onnx").is_dir():
        raise ValueError(f"Tiny TTS model for {lang!r} not found at {path}; download sulabhkatiyar/indic-tiny-tts-{LANG_DIR[lang]} (onnx/ folder) there")
    return path


@functools.cache
def _load(lang: str):
    """Load each language model once per process. Every model folder ships a package with the same name,
    so drop the previous language's modules first or a second language would run the first one's code."""
    path = model_dir(lang)
    for name in [n for n in sys.modules if n == "indic_tiny_tts" or n.startswith("indic_tiny_tts.")]:
        del sys.modules[name]
    sys.path.insert(0, str(path))
    try:
        from indic_tiny_tts import TinyTTSOnnx

        return TinyTTSOnnx.from_pretrained(str(path))
    finally:
        sys.path.remove(str(path))


@functools.lru_cache(maxsize=64)  # repeated lines (the greeting, FAQ answers) are synthesised once per process
def _render(tts, voice: str, text: str) -> bytes:
    wav = tts.synthesize(text, voice=voice)
    return (np.clip(wav, -1.0, 1.0) * 32767).astype(np.int16).tobytes()


def available(lang: str) -> bool:
    return (MODEL_ROOT / f"indic-tiny-tts-{LANG_DIR[lang]}" / "onnx").is_dir()


@functools.lru_cache(maxsize=8)
def wav_8k(lang: str, voice: str, text: str) -> bytes:
    """One line as an 8 kHz WAV, what a phone line carries."""
    tts = _load(lang)
    x = np.frombuffer(_render(tts, voice, text), np.int16)
    x = soxr.resample(x, tts.sample_rate, 8000)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(x.tobytes())
    return buf.getvalue()


def warm(tenants) -> None:
    """Load every installed language model and render each tenant's greeting now, so neither the first call nor the first language switch waits."""
    for lang in filter(available, LANG_DIR):
        _load(lang)
    for t in tenants:
        _render(_load(t.default_language), t.voice, _SPEAKABLE.sub("", _DIRECTIONS.sub("", t.greeting_for(t.default_language))))


class TinyTTSService(TTSService):
    Settings = TinyTTSSettings
    _settings: Settings

    def __init__(self, *, lang: str, voice: str = "male", **kwargs):
        if voice not in VOICES:
            raise ValueError(f"voice must be one of {VOICES}, got {voice!r}")
        super().__init__(
            push_start_frame=True,
            push_stop_frames=True,
            settings=self.Settings(model=None, voice=voice, language=None),
            **kwargs,
        )
        self._lang = lang
        self._tts = _load(lang)

    def can_generate_metrics(self) -> bool:
        return True

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        try:
            await self.start_tts_usage_metrics(text)
            lang = dominant(text, self._lang)  # each reply is spoken by the model of the language it is written in
            tts = self._tts if lang == self._lang or not available(lang) else await asyncio.to_thread(_load, lang)  # no model installed: the default voice reads it
            pcm = await asyncio.to_thread(_render, tts, self._settings.voice, _SPEAKABLE.sub("", _DIRECTIONS.sub("", text)))

            async def one_chunk():
                yield pcm

            async for frame in self._stream_audio_frames_from_iterator(one_chunk(), in_sample_rate=tts.sample_rate, context_id=context_id):
                await self.stop_ttfb_metrics()
                yield frame
        except Exception as e:
            logger.error(f"{self} exception: {e}")
            yield ErrorFrame(error=f"Tiny TTS failed: {e}")
        finally:
            await self.stop_ttfb_metrics()
