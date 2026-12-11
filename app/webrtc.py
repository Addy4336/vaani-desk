"""Browser test bench: SmallWebRTC offer endpoint + Pipecat's prebuilt test page, running the real bot.

Off unless ENABLE_WEBRTC=1; ECHO=1 swaps the bot for a plain echo. The tenant comes from the offer's
request_data.tenant_id (default: the first agent, from Supabase or tenants.yaml).
shortcut: /api/offer is unauthenticated and skips the spend guard (MAX_CALL_SECONDS still caps each
session), fine on localhost, add the signed-token check (plivo_xml.read_token) before exposing it.
"""

import asyncio
import io
import os
import uuid
import wave
from collections.abc import Awaitable, Callable

from fastapi import BackgroundTasks, Body, FastAPI, HTTPException, Response
from loguru import logger

from pipecat.frames.frames import InputAudioRawFrame, OutputAudioRawFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.pipeline.worker import PipelineWorker
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.request_handler import (
    SmallWebRTCPatchRequest,
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.workers.runner import WorkerRunner

from app import services, store, tiny_tts
from app.config import LANGS, Tenant
from app.tiny_tts import VOICES

WEB_SAMPLE_RATE = 16000


class Echo(FrameProcessor):
    """transport.output() only plays OutputAudioRawFrame, so turn caller audio into that."""

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if isinstance(frame, InputAudioRawFrame):
            frame = OutputAudioRawFrame(audio=frame.audio, sample_rate=frame.sample_rate, num_channels=frame.num_channels)
        await self.push_frame(frame, direction)


def _transport(connection: SmallWebRTCConnection) -> SmallWebRTCTransport:
    return SmallWebRTCTransport(
        webrtc_connection=connection, params=TransportParams(audio_in_enabled=True, audio_out_enabled=True)
    )


async def run_web(connection: SmallWebRTCConnection, tenant: Tenant) -> None:
    from app import bot  # late import: keeps the bot's heavy imports out of echo-only runs and tests

    session = uuid.uuid4().hex
    await bot.run_bot(_transport(connection), f"web-{session}", tenant, store.caller_hash("web"), "web", WEB_SAMPLE_RATE)


async def run_echo(connection: SmallWebRTCConnection, tenant: Tenant | None = None) -> None:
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

    # The prebuilt client calls /start, then posts its offer to /sessions/{id}/api/offer.
    @app.post("/start")
    async def start():
        return {"sessionId": str(uuid.uuid4())}

    @app.post("/api/offer")
    @app.post("/sessions/{session_id}/api/offer")
    async def offer(background_tasks: BackgroundTasks, body: dict = Body(...), session_id: str | None = None):
        # the JS client sends requestData (camelCase); a typed body would drop it silently, so parse the way Pipecat's runner does
        try:
            request = SmallWebRTCRequest.from_dict(body)
        except TypeError:
            raise HTTPException(status_code=400, detail="bad offer")
        data = request.request_data or {}
        wanted = data.get("tenant_id") if isinstance(data, dict) else None
        tenants = await get_tenants()
        tenant = tenants.get(wanted) if wanted else next(iter(tenants.values()))
        if tenant is None:
            raise HTTPException(status_code=404, detail="unknown tenant")
        run = run_echo if os.getenv("ECHO") == "1" else run_web
        missing = [] if run is run_echo else services.missing_env()
        if missing:
            raise HTTPException(status_code=503, detail=f"missing in .env: {', '.join(missing)}")

        async def on_connection(connection: SmallWebRTCConnection):
            background_tasks.add_task(run, connection, tenant)

        return await handler.handle_web_request(request=request, webrtc_connection_callback=on_connection)

    # shortcut: /api/say is unauthenticated, fine on localhost, gate it (token or session) before public hosting.
    @app.post("/api/say")
    async def say(body: dict = Body(...)):
        text, lang, voice = body.get("text"), body.get("lang"), body.get("voice")
        text = text.strip() if isinstance(text, str) else ""
        if not 1 <= len(text) <= 300 or lang not in LANGS or voice not in VOICES:
            raise HTTPException(status_code=400, detail="text 1-300 chars, lang gu|hi|en, voice male|female")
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
