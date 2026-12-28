"""Browser test bench: SmallWebRTC offer endpoint + Pipecat's prebuilt test page, running the real bot.

Off unless ENABLE_WEBRTC=1; ECHO=1 swaps the bot for a plain echo. The tenant comes from the offer's
request_data.tenant_id (default: the first agent, from Supabase or tenants.yaml); request_data.lang (gu, hi, en) overrides its language.
Unauthenticated, so /api/offer and /api/say are rate limited per client IP, browser sessions are capped
(MAX_WEB_SESSIONS) and pass the daily spend guard keyed "web:<ip>". See docs/SECURITY.md.
"""

import asyncio
import hmac
import io
import os
import time
import uuid
import wave
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import replace

from fastapi import BackgroundTasks, Body, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
import httpx
from loguru import logger

from pipecat.frames.frames import InputAudioRawFrame, OutputAudioRawFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.pipeline.worker import PipelineWorker
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc import request_handler
from pipecat.transports.smallwebrtc.connection import IceServer, SmallWebRTCConnection
from pipecat.transports.smallwebrtc.request_handler import (
    SmallWebRTCPatchRequest,
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.workers.runner import WorkerRunner

from app import guard, services, store, tiny_tts
from app.config import LANGS, Tenant
from app.tiny_tts import VOICES

WEB_SAMPLE_RATE = 16000
active_sessions = 0  # browser sessions running now, capped by MAX_WEB_SESSIONS


class HourlyLimit:
    """shortcut: in-memory and per process (resets on restart, not shared between instances); move to Redis/Supabase when scaling out."""

    max_keys = 10000  # addresses tracked at once; past this, new ones are refused so memory cannot grow without bound

    def __init__(self, per_hour: int):
        self.per_hour, self.hits = per_hour, {}

    def allow(self, key: str, now: float | None = None) -> bool:
        now = now or time.monotonic()
        q = self.hits.pop(key, None)  # re-inserted below, so the dict stays in last-use order and idle keys sit at the front
        while self.hits and not ((first := next(iter(self.hits.values()))) and first[-1] > now - 3600):
            del self.hits[next(iter(self.hits))]
        if q is None:
            if len(self.hits) >= self.max_keys:
                return False  # fail closed: refuse a new address rather than grow the table
            q = deque()
        self.hits[key] = q
        while q and q[0] <= now - 3600:
            q.popleft()
        if len(q) >= self.per_hour:
            return False
        q.append(now)
        return True


def client_ip(request: Request) -> str:
    """The visitor's address as the web app's /bot proxy saw it, or the socket peer.

    x-vaani-client-ip is trusted only with the right x-vaani-proxy-secret (BOT_PROXY_SECRET), so a caller who finds the
    tunnel address cannot pick a fresh key per request; without it everyone behind the tunnel shares one key (fail closed).
    """
    secret = os.getenv("BOT_PROXY_SECRET", "")
    sent = request.headers.get("x-vaani-proxy-secret", "")
    if secret and hmac.compare_digest(sent.encode(), secret.encode()) and (ip := request.headers.get("x-vaani-client-ip", "").strip()):
        return ip
    return request.client.host if request.client else "unknown"


STUN_URL = "stun:stun.cloudflare.com:3478"
ICE_TTL = 600  # seconds a Cloudflare credential lives; the browser gets them too, so a leaked set dies fast
_ice = {"servers": [{"urls": [STUN_URL]}], "fresh_until": 0.0}
_ice_lock = asyncio.Lock()  # one Cloudflare call per refresh, and a slow failure cannot overwrite fresh credentials


async def ice_servers() -> list[dict]:
    """STUN, plus Cloudflare TURN credentials when CF_TURN_KEY_ID and CF_TURN_API_TOKEN are set.

    Cached: handed out while at least half the TTL is left, so no set given out has less than 5 minutes to live.
    Any Cloudflare failure logs and falls back to STUN for 30 s, so a Cloudflare outage never breaks a call or hammers its API.
    """
    key, token = os.getenv("CF_TURN_KEY_ID"), os.getenv("CF_TURN_API_TOKEN")
    if not (key and token):
        return [{"urls": [STUN_URL]}]
    async with _ice_lock:
        now = time.monotonic()
        if now < _ice["fresh_until"]:
            return _ice["servers"]
        try:
            async with httpx.AsyncClient(timeout=5) as http:
                r = await http.post(
                    f"https://rtc.live.cloudflare.com/v1/turn/keys/{key}/credentials/generate-ice-servers",
                    headers={"Authorization": f"Bearer {token}"},
                    json={"ttl": ICE_TTL},
                )
                r.raise_for_status()
                # known keys only: aiortc's RTCIceServer raises on any field Cloudflare might add
                servers = [{k: s[k] for k in ("urls", "username", "credential") if k in s} for s in r.json()["iceServers"]]
            if not servers or not all(_valid_ice(s) for s in servers):
                raise ValueError("unexpected iceServers shape")
            _ice.update(servers=servers, fresh_until=now + ICE_TTL / 2)
        except Exception as e:
            logger.warning("Cloudflare TURN unavailable, using STUN only: {}", type(e).__name__)  # type only: never the token
            _ice.update(servers=[{"urls": [STUN_URL]}], fresh_until=now + 30)
        return _ice["servers"]


def _int_env(name: str, default: int) -> int:
    # .env.example leaves these blank, and load_dotenv turns a blank into "" (not unset)
    return int(os.getenv(name) or default)


def _valid_ice(s: dict) -> bool:
    urls = s.get("urls")
    urls = [urls] if isinstance(urls, str) else urls
    if not urls or not all(isinstance(u, str) and u.startswith(("stun:", "turn:", "turns:")) for u in urls):
        return False
    # a TURN url without both credentials makes the browser reject the whole config
    return all(u.startswith("stun:") for u in urls) or bool(s.get("username") and s.get("credential"))


def too_many(message: str, reason: str = "rate") -> JSONResponse:
    # reason ("rate" | "daily" | "busy") is the stable field the web app reads; detail is for people
    return JSONResponse({"error": "rate_limited", "reason": reason, "detail": message}, status_code=429)


class Echo(FrameProcessor):
    """transport.output() only plays OutputAudioRawFrame, so turn caller audio into that."""

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if isinstance(frame, InputAudioRawFrame):
            frame = OutputAudioRawFrame(audio=frame.audio, sample_rate=frame.sample_rate, num_channels=frame.num_channels)
        await self.push_frame(frame, direction)


class _ClosingConnection(SmallWebRTCConnection):
    """Pipecat's handler builds the connection and calls initialize() before our callback, so a bad offer leaks it; close it here."""

    async def initialize(self, sdp: str, type: str):
        try:
            await super().initialize(sdp, type)
        except BaseException:
            try:
                await self._close()
            except Exception:
                logger.exception("closing a failed offer's connection")  # keep the original error as the one raised
            raise


request_handler.SmallWebRTCConnection = _ClosingConnection  # the handler looks the class up by this name


def _transport(connection: SmallWebRTCConnection) -> SmallWebRTCTransport:
    return SmallWebRTCTransport(
        webrtc_connection=connection, params=TransportParams(audio_in_enabled=True, audio_out_enabled=True)
    )


async def run_web(connection: SmallWebRTCConnection, tenant: Tenant, key: str = "web:unknown") -> None:
    from app import bot  # late import: keeps the bot's heavy imports out of echo-only runs and tests

    session = uuid.uuid4().hex
    await bot.run_bot(_transport(connection), f"web-{session}", tenant, store.caller_hash(key), "web", WEB_SAMPLE_RATE)


async def run_echo(connection: SmallWebRTCConnection, tenant: Tenant | None = None, key: str = "") -> None:
    transport = _transport(connection)
    worker = PipelineWorker(Pipeline([transport.input(), Echo(), transport.output()]))

    @transport.event_handler("on_client_disconnected")
    async def on_disconnected(transport, client):
        await worker.cancel()

    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)
    await runner.run()
    logger.info("echo session ended")


def mount(app: FastAPI, get_tenants: Callable[[], Awaitable[dict[str, Tenant]]]) -> None:
    handler = SmallWebRTCRequestHandler()
    offer_limit = HourlyLimit(_int_env("OFFER_LIMIT_PER_HOUR", 6))
    say_limit = HourlyLimit(_int_env("SAY_LIMIT_PER_HOUR", 60))
    ice_limit = HourlyLimit(_int_env("ICE_LIMIT_PER_HOUR", 60))
    max_sessions = _int_env("MAX_WEB_SESSIONS", 3)
    tts_slots = asyncio.Semaphore(2)  # Tiny TTS renders on this server's CPU, which the live calls need too

    # The prebuilt client calls /start, then posts its offer to /sessions/{id}/api/offer.
    @app.post("/start")
    async def start():
        return {"sessionId": str(uuid.uuid4())}

    @app.post("/api/offer")
    @app.post("/sessions/{session_id}/api/offer")
    async def offer(request: Request, background_tasks: BackgroundTasks, body: dict = Body(...), session_id: str | None = None):
        global active_sessions
        # the JS client sends requestData (camelCase); a typed body would drop it silently, so parse the way Pipecat's runner does
        try:
            offer_req = SmallWebRTCRequest.from_dict(body)
        except TypeError:
            raise HTTPException(status_code=400, detail="bad offer")
        if offer_req.pc_id and offer_req.pc_id in handler._pcs_map:  # renegotiation of a live session: it already passed the checks and holds its slot
            return await handler.handle_web_request(request=offer_req, webrtc_connection_callback=lambda c: asyncio.sleep(0))  # callback unused: the live connection is reused
        ip = client_ip(request)
        if not offer_limit.allow(ip):
            return too_many("too many test calls from this address, try again in an hour")
        data = offer_req.request_data or {}
        wanted = data.get("tenant_id") if isinstance(data, dict) else None
        tenants = await get_tenants()
        tenant = tenants.get(wanted) if wanted else next(iter(tenants.values()))
        if tenant is None:
            raise HTTPException(status_code=404, detail="unknown tenant")
        if isinstance(data, dict) and data.get("lang") in LANGS:  # the visitor picked a language: hear, greet and answer in it from the first word
            tenant = replace(tenant, default_language=data["lang"], fixed_language=True)
        run = run_echo if os.getenv("ECHO") == "1" else run_web
        missing = [] if run is run_echo else services.missing_env()
        if missing:
            raise HTTPException(status_code=503, detail=f"missing in .env: {', '.join(missing)}")
        key = f"web:{ip}"
        allowed, reason = guard.check(key)
        if not allowed:
            return too_many(f"daily call limit reached ({reason}), try again tomorrow", "daily")
        handler.update_ice_servers([IceServer(**s) for s in await ice_servers()])  # before the busy check: no await may sit between it and taking the slot
        if active_sessions >= max_sessions:
            return too_many("all test lines are busy, try again in a few minutes", "busy")

        async def session(connection: SmallWebRTCConnection):
            global active_sessions
            try:
                await run(connection, tenant, key)
            finally:
                active_sessions -= 1

        started = False
        opened = None

        async def on_connection(connection: SmallWebRTCConnection):
            nonlocal started, opened
            started = True
            opened = connection
            background_tasks.add_task(session, connection)

        active_sessions += 1  # taken before the await, so parallel offers cannot all pass the check
        try:
            return await handler.handle_web_request(request=offer_req, webrtc_connection_callback=on_connection)
        except BaseException:
            started = False  # the session task only runs with a response, so a failed offer never starts it even after the callback
            if opened:  # failed after the callback (no answer): Pipecat's handler neither closes nor tracks it; a failure inside initialize() is closed by _ClosingConnection
                try:
                    await opened.disconnect()
                except Exception:
                    logger.exception("failed offer: could not close its peer connection")
            raise
        finally:
            if not started:  # failed: nothing new to hold
                active_sessions -= 1

    @app.get("/api/ice")
    async def ice(request: Request):
        if not ice_limit.allow(client_ip(request)):
            return too_many("too many connection checks from this address, try again later")
        return JSONResponse({"iceServers": await ice_servers()}, headers={"Cache-Control": "no-store"})

    @app.post("/api/say")
    async def say(request: Request, body: dict = Body(...)):
        if not say_limit.allow(client_ip(request)):
            return too_many("too many voice previews from this address, try again later")
        text, lang, voice = body.get("text"), body.get("lang"), body.get("voice")
        text = text.strip() if isinstance(text, str) else ""
        if not 1 <= len(text) <= 300 or lang not in LANGS or voice not in VOICES:
            raise HTTPException(status_code=400, detail="text 1-300 chars, lang gu|hi|en, voice male|female")
        if tts_slots.locked():
            return too_many("voice previews are busy, try again in a moment", "busy")
        async with tts_slots:
            try:
                tts = await asyncio.to_thread(tiny_tts._load, lang)
            except ValueError:
                raise HTTPException(status_code=503, detail=f"no Tiny TTS model installed for {lang}")
            pcm = await asyncio.to_thread(tiny_tts._render, tts, voice, tiny_tts._SPEAKABLE.sub("", tiny_tts._DIRECTIONS.sub("", text)))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(tts.sample_rate)
            w.writeframes(pcm)
        return Response(buf.getvalue(), media_type="audio/wav")

    @app.patch("/api/offer")
    @app.patch("/sessions/{session_id}/api/offer")
    async def ice_candidate(request: SmallWebRTCPatchRequest, session_id: str | None = None):
        await handler.handle_patch_request(request)
        return {"status": "success"}

    from pipecat_ai_prebuilt.frontend import PipecatPrebuiltUI

    app.mount("/client", PipecatPrebuiltUI)
