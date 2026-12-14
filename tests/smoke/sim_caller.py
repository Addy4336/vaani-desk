"""End-to-end check against a RUNNING server (ENABLE_WEBRTC=1): a simulated Gujarati caller joins over WebRTC,
speaks scripted lines, waits for each bot reply, and saves the whole call as a wav. Uses real STT/LLM/TTS.

    .venv\\Scripts\\python tests\\smoke\\sim_caller.py [--url http://localhost:8000] [--tenant dr_shah_dental]

Caller lines are synthesised with Azure TTS (free tier, same keys as .env) and cached in data/voice_test/.
"""

import argparse
import asyncio
import fractions
import os
import time
import wave
from pathlib import Path

import httpx
import numpy as np
from aiortc import RTCPeerConnection, RTCSessionDescription
from aiortc.mediastreams import MediaStreamTrack
from av import AudioFrame
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
LINES = [
    "નમસ્તે, મારું નામ આદિત્ય છે. મારે કાલે સાંજે પાંચ વાગ્યે ચેકઅપ અને ક્લિનિંગ માટે અપોઇન્ટમેન્ટ જોઈએ છે.",
    "હા, બરાબર છે.",
    "આભાર, બસ આટલું જ.",
]
# A call that switches language: Gujarati, then Hindi, then English. Run with --script mixed.
MIXED = [
    ("gu", "નમસ્તે, મારે કાલે સાંજે પાંચ વાગ્યે ચેકઅપ અને ક્લિનિંગ માટે અપોઇન્ટમેન્ટ જોઈએ છે."),
    ("hi", "मेरा नाम आदित्य है।"),
    ("en", "Yes, that is correct."),
    ("en", "No, that is all. Thank you."),
]
VOICES = {"gu": "gu-IN-DhwaniNeural", "hi": "hi-IN-SwaraNeural", "en": "en-IN-NeerjaNeural"}
RATE = 48000


def caller_clip(i: int, text: str, lang: str = "gu", script: str = "") -> np.ndarray:
    path = ROOT / "data" / "voice_test" / f"sim_{script}line{i}.pcm"
    if not path.exists():
        import azure.cognitiveservices.speech as speechsdk

        cfg = speechsdk.SpeechConfig(subscription=os.environ["AZURE_SPEECH_KEY"], region=os.environ["AZURE_SPEECH_REGION"])
        cfg.speech_synthesis_voice_name = VOICES[lang]
        cfg.set_speech_synthesis_output_format(speechsdk.SpeechSynthesisOutputFormat.Raw16Khz16BitMonoPcm)
        result = speechsdk.SpeechSynthesizer(speech_config=cfg, audio_config=None).speak_text_async(text).get()
        assert result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted, result.reason
        path.write_bytes(result.audio_data)
    x = np.frombuffer(path.read_bytes(), np.int16).astype(np.float32)
    return np.interp(np.linspace(0, len(x) - 1, len(x) * 3), np.arange(len(x)), x).astype(np.int16)  # 16k -> 48k


class Caller(MediaStreamTrack):
    kind = "audio"

    def __init__(self):
        super().__init__()
        self.queue = np.zeros(0, np.int16)
        self.t0 = None
        self.n = 0
        self.spoke_until = 0.0

    def say(self, pcm: np.ndarray):
        self.queue = np.concatenate([self.queue, pcm])
        self.spoke_until = time.monotonic() + len(self.queue) / RATE

    async def recv(self):
        self.t0 = self.t0 or time.monotonic()
        await asyncio.sleep(max(0, self.t0 + self.n * 960 / RATE - time.monotonic()))
        chunk, self.queue = self.queue[:960], self.queue[960:]
        chunk = np.pad(chunk, (0, 960 - len(chunk)))
        frame = AudioFrame.from_ndarray(chunk[None, :], format="s16", layout="mono")
        frame.sample_rate, frame.pts, frame.time_base = RATE, self.n * 960, fractions.Fraction(1, RATE)
        self.n += 1
        return frame


async def main(url: str, tenant: str, script: str):
    caller, heard = Caller(), []  # heard: (monotonic time, rms, samples, sample rate)
    pc = RTCPeerConnection()
    pc.addTrack(caller)

    @pc.on("track")
    def on_track(track):
        async def read():
            while True:
                f = await track.recv()
                a = f.to_ndarray().reshape(-1, len(f.layout.channels))[:, 0].astype(np.int16)
                heard.append((time.monotonic(), float(np.sqrt(np.mean(a.astype(np.float32) ** 2))), a, f.sample_rate))

        asyncio.ensure_future(read())

    await pc.setLocalDescription(await pc.createOffer())
    r = httpx.post(f"{url}/api/offer", timeout=30, json={
        "sdp": pc.localDescription.sdp, "type": pc.localDescription.type, "request_data": {"tenant_id": tenant}})
    r.raise_for_status()
    await pc.setRemoteDescription(RTCSessionDescription(sdp=r.json()["sdp"], type=r.json()["type"]))
    start = time.monotonic()

    def bot_active(window=1.4):
        return any(t > time.monotonic() - window and rms > 300 for t, rms, *_ in heard[-80:])

    async def wait_bot_turn(label: str, after: float, first_timeout=25):
        """Seconds from `after` (our last word) to the bot's first sound, then wait for the bot to go quiet."""
        began = time.monotonic()
        while True:
            t = next((t for t, rms, *_ in heard if t > after and rms > 300), None)
            if t is not None:
                break
            if time.monotonic() - began > first_timeout:
                print(f"  !! no bot speech within {first_timeout}s after {label}")
                return None
            await asyncio.sleep(0.05)
        while bot_active():
            await asyncio.sleep(0.1)
        return t - after

    print("call started, waiting for the greeting")
    lat = await wait_bot_turn("connect", start)
    print(f"  greeting heard after {lat:.1f}s" if lat is not None else "  NO GREETING")
    lines = MIXED if script == "mixed" else [("gu", t) for t in LINES]
    for i, (lang, line) in enumerate(lines):
        caller.say(caller_clip(i, line, lang, "mixed_" if script == "mixed" else ""))
        while time.monotonic() < caller.spoke_until + 0.1:
            await asyncio.sleep(0.05)
        lat = await wait_bot_turn(f"line {i + 1}", caller.spoke_until)
        print(f"  line {i + 1}: bot answered after {lat:.1f}s" if lat is not None else f"  line {i + 1}: NO ANSWER")
    await asyncio.sleep(1)
    await pc.close()

    rate = heard[0][3] if heard else RATE
    audio = np.concatenate([h[2] for h in heard]) if heard else np.zeros(0, np.int16)
    out = ROOT / "data" / "voice_test" / "sim_call_bot.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(audio.tobytes())
    print(f"bot audio saved: {out} ({len(audio) / rate:.0f}s)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--tenant", default="dr_shah_dental")
    ap.add_argument("--script", choices=["gujarati", "mixed"], default="gujarati")
    asyncio.run(main(**vars(ap.parse_args())))
