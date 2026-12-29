"""One phone call = one Pipecat pipeline, with a hard time limit and per-call records."""

from __future__ import annotations

import asyncio
import os
import time

from fastapi import WebSocket
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.frames.frames import EndFrame, FunctionCallResultProperties, TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.processors.frameworks.rtvi import RTVIServerMessageFrame
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
from pipecat.serializers.plivo import PlivoFrameSerializer
from pipecat.turns.user_mute import FunctionCallUserMuteStrategy, MuteUntilFirstBotCompleteUserMuteStrategy
from pipecat.turns.user_stop import SpeechTimeoutUserTurnStopStrategy
from pipecat.turns.user_start.min_words_user_turn_start_strategy import MinWordsUserTurnStartStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.workers.runner import WorkerRunner

from app import phrases, store
from app.config import Tenant, build_system_prompt
from app.gate import ConfirmGate
from app.hangup import AutoHangup, says_bye
from app.lang import mix_summary, turn_language
from app.services import SAMPLE_RATE, build_llm, build_stt, build_tts
from app.tools import SCHEMAS, BookingTools

MAX_CALL_SECONDS = int(os.getenv("MAX_CALL_SECONDS", "300"))
END_GRACE_SECONDS = 10


def plivo_transport(websocket: WebSocket, stream_id: str, call_id: str) -> FastAPIWebsocketTransport:
    serializer = PlivoFrameSerializer(
        stream_id=stream_id,
        call_id=call_id,
        auth_id=os.environ["PLIVO_AUTH_ID"],
        auth_token=os.environ["PLIVO_AUTH_TOKEN"],
        params=PlivoFrameSerializer.InputParams(auto_hang_up=True),
    )
    return FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(audio_in_enabled=True, audio_out_enabled=True, add_wav_header=False, serializer=serializer),
    )


def turn_strategies() -> UserTurnStrategies:
    """When the caller's turn starts and ends. It starts on recognised words, never on sound alone: on a phone line a cough or
    a click used to cancel the reply being prepared, then leave 5 s of silence while waiting for words that never came."""
    return UserTurnStrategies(
        start=[MinWordsUserTurnStartStrategy(min_words=1)],
        # shortcut: smart-turn v3 has no Gujarati, so a plain pause timer ends the caller's turn; tune the 0.6 s by ear.
        stop=[SpeechTimeoutUserTurnStopStrategy(user_speech_timeout=0.6)],
    )


def mute_strategies() -> list:
    """When the caller is not listened to: during the greeting (echo would cut it off), and while a booking step runs
    (speaking then used to cancel it half-way, after the write, with the model left to guess the result)."""
    return [MuteUntilFirstBotCompleteUserMuteStrategy(), FunctionCallUserMuteStrategy()]


async def deliver(params, result: dict) -> None:
    """Return a tool result. When it carries the exact words to say, speak them straight to TTS and skip the second LLM request
    (TTSSpeakFrame also lands in the context as the assistant turn and in on_assistant_turn_stopped); otherwise let the LLM answer."""
    say = result.get("say")
    if not say:
        await params.result_callback(result)
        return
    await params.result_callback(result, properties=FunctionCallResultProperties(run_llm=False))
    await params.llm.push_frame(TTSSpeakFrame(say))


async def run_bot(transport, call_id: str, tenant: Tenant, caller_hash: str, caller_tail: str, sample_rate: int = SAMPLE_RATE, phone: bool = False) -> None:
    transcript: list[dict] = []
    gate = ConfirmGate()
    tools = BookingTools(tenant, call_id, gate, test=not phone)  # anyone can open a browser call, so it never takes a real slot
    heard: list[str] = []
    booked = {"done": False}

    llm = build_llm(build_system_prompt(tenant))
    llm.check = tools.check_reply

    # Pipecat calls handler(params) only; the LLM's arguments are in params.arguments.
    async def get_free_slots(params):
        await params.result_callback(await asyncio.to_thread(tools.free_slots, params.arguments.get("date")))

    async def propose_booking(params):
        a = params.arguments
        result = await asyncio.to_thread(tools.propose, a.get("name") or "", a.get("service") or "", a.get("slot") or "", a.get("date"), a.get("language"))
        logger.info(f"call {call_id} propose_booking: {result.get('error') or 'ok'} day={a.get('date')} slot={a.get('slot')}")  # no caller name in logs
        await deliver(params, result)

    async def confirm_booking(params):
        result = await asyncio.to_thread(tools.confirm, params.arguments.get("token") or "", params.arguments.get("language"))
        logger.info(f"call {call_id} confirm_booking: {result.get('error') or 'booked'}")
        booked["done"] = booked["done"] or result.get("ok", False)
        if result.get("ok"):  # the browser test panel shows it as a posted slip; phone calls ignore it
            b = result["booked"]
            await params.llm.push_frame(RTVIServerMessageFrame(data={"type": "booking", "booking": {"name": b["name"], "service": b["service"], "when": f"{b['day']} {b['slot']}"}}))
        await deliver(params, result)

    @llm.event_handler("on_error")
    async def on_llm_error(processor, error):
        logger.warning(f"call {call_id} no model answered, asking the caller to repeat")
        await processor.push_frame(TTSSpeakFrame(phrases.say_again(tools.lang)))

    llm.register_function("get_free_slots", get_free_slots)
    llm.register_function("propose_booking", propose_booking)
    llm.register_function("confirm_booking", confirm_booking)

    context = LLMContext(tools=SCHEMAS)
    user_agg, assistant_agg = LLMContextAggregatorPair(
        context, user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer(), user_mute_strategies=mute_strategies(),
            user_turn_strategies=turn_strategies(),
        )
    )

    @user_agg.event_handler("on_user_turn_stopped")
    async def on_user_turn_stopped(aggregator, strategy, message):
        text = getattr(message, "content", "") or ""
        if text:  # an empty or noise turn is not the caller's reply to a read-back
            gate.note_user_turn()
            tools.hear(text)
            transcript.append({"role": "caller", "text": text, "lang": turn_language(text)})  # the recogniser writes every language in one script, so mark the real one
            heard.append(text)
            if says_bye(text):
                hangup.bye()
            logger.info(f"call {call_id} caller: {len(text)} chars {transcript[-1]['lang']}")  # the words go to the calls table, not the log

    @assistant_agg.event_handler("on_assistant_turn_stopped")
    async def on_assistant_turn_stopped(aggregator, message):
        text = getattr(message, "content", "") or ""
        if text:
            transcript.append({"role": "agent", "text": text, "lang": turn_language(text)})
            tools.said(text)
            hangup.arm(text)
        logger.info(f"call {call_id} bot: {len(text)} chars")

    async def hang_up():
        logger.info(f"call {call_id} conversation over, hanging up")
        await worker.queue_frames([EndFrame()])  # the phone serializer ends the Plivo call with it

    hangup = AutoHangup(hang_up)
    pipeline = Pipeline([transport.input(), build_stt(tenant), user_agg, llm, build_tts(tenant, sample_rate, phone), transport.output(), hangup, assistant_agg])
    worker = PipelineWorker(
        pipeline,
        params=PipelineParams(audio_in_sample_rate=sample_rate, audio_out_sample_rate=sample_rate, enable_metrics=True),
    )

    started = time.monotonic()

    @transport.event_handler("on_client_connected")
    async def on_connected(transport, ws):
        logger.info(f"call {call_id} connected tenant={tenant.id}")
        # the written greeting is spoken as is (no LLM), and the caller is muted until it finishes so echo cannot cut it off
        await worker.queue_frames([TTSSpeakFrame(tenant.greeting_for(tenant.default_language))])

    @transport.event_handler("on_client_disconnected")
    async def on_disconnected(transport, ws):
        await worker.cancel()

    async def hard_stop():
        await asyncio.sleep(MAX_CALL_SECONDS)
        logger.warning(f"call {call_id} hit {MAX_CALL_SECONDS}s limit, ending")
        await worker.queue_frames([EndFrame()])
        await asyncio.sleep(END_GRACE_SECONDS)  # the EndFrame queues behind a stuck LLM or TTS request
        logger.error(f"call {call_id} still running {END_GRACE_SECONDS}s after the limit, cancelling")
        await worker.cancel()

    # recorded only once everything is built: a call that cannot start must not stay open and use up the daily minutes
    store.start_call(call_id, tenant.id, caller_hash, caller_tail)
    await asyncio.to_thread(store.log_call, call_id, tenant.id, phone, caller_tail)
    guard_task = asyncio.create_task(hard_stop())
    try:
        runner = WorkerRunner(handle_sigint=False)
        await runner.add_workers(worker)
        await runner.run()
    finally:
        guard_task.cancel()
        outcome = "booked" if booked["done"] else ("timeout" if time.monotonic() - started >= MAX_CALL_SECONDS - 1 else "answered")
        try:
            await asyncio.to_thread(store.end_call, call_id, outcome, mix_summary(heard))
        except Exception:
            logger.exception(f"call {call_id} end not saved locally")  # ERROR level; the Supabase record below still goes out
        await asyncio.to_thread(store.log_call, call_id, tenant.id, phone, caller_tail, None, seconds=round(time.monotonic() - started, 1), outcome=outcome, languages=tools.call_lang.counts, transcript=transcript)
        logger.info(f"call {call_id} ended outcome={outcome}")
