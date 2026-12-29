"""HTTP + websocket entry points.

POST/GET /answer  -> Plivo asks what to do with a new call. We pick the tenant by dialled number,
                     run spend guards, and answer with <Stream> XML (or a polite spoken refusal).
WS       /ws      -> Plivo audio stream, one Pipecat pipeline per call.
GET      /health, /api/calls, /api/bookings (Authorization: Bearer DASHBOARD_TOKEN), /dashboard (data-less page).
"""

from __future__ import annotations

import asyncio
import hmac
import os
import sys
from dataclasses import replace
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import HTMLResponse, Response
from loguru import logger

load_dotenv()
# Pipecat's DEBUG lines carry what callers say (names included), so they are off unless asked for.
logger.remove()
logger.add(sys.stderr, level=os.getenv("LOG_LEVEL", "INFO"))

from app import guard, plivo_xml, store, tiny_tts  # noqa: E402
from app.config import LANGS, load_tenants, supabase_tenants, tenant_for_number  # noqa: E402

dev = os.getenv("APP_ENV") == "dev"
app = FastAPI(title="VaaniDesk", docs_url="/docs" if dev else None, redoc_url="/redoc" if dev else None, openapi_url="/openapi.json" if dev else None)
tenants = load_tenants(os.getenv("TENANTS_FILE", "tenants.yaml"))  # fallback when Supabase is not configured
XML = "application/xml"


async def current_tenants() -> dict:
    """Agents as they are now: Supabase (cached a few seconds) when configured, else tenants.yaml."""
    return await asyncio.to_thread(supabase_tenants) or tenants

# The language menu of a phone call, keys 1 to 3 in this order; each line is spoken by the voice of its own language.
MENU = {"gu": "ગુજરાતી માટે એક દબાવો.", "hi": "हिन्दी के लिए दो दबाएँ।", "en": "For English, press three."}

if os.getenv("TTS_PROVIDER") == "tiny":
    tiny_tts.warm(tenants.values())

@app.on_event("startup")
async def _preload() -> None:
    """The first call after a start otherwise waits about 7 s (measured on a real call) for these imports, in silence."""
    if os.getenv("WARM_ON_START", "1") != "1":
        return
    from app import services

    def load() -> None:
        from app import bot  # noqa: F401  (Pipecat, Silero, the pipeline)
        from pipecat.runner.utils import parse_telephony_websocket  # noqa: F401

        try:
            services.preload(tenants)
            for voice, lang in [(v, lang) for v in {t.voice for t in tenants.values()} for lang in MENU if tiny_tts.available(lang)]:
                tiny_tts.wav_8k(lang, voice, MENU[lang])  # Plivo fetches these while the caller waits
        except Exception as e:  # a missing key must not stop the server: calls report it by name
            logger.warning(f"preload skipped: {e}")

    await asyncio.to_thread(load)
    logger.info("preloaded: first call starts warm")


def missing_config() -> list[str]:
    """Env KEY NAMES (never values) a phone call needs but doesn't have."""
    from app import services

    return services.missing_env() + ([] if token_secret() else ["STREAM_TOKEN_SECRET or PLIVO_AUTH_TOKEN"])


@app.on_event("startup")
async def _check_env() -> None:
    if missing := missing_config():
        logger.error(f"missing env, phone calls will be refused: {', '.join(missing)}")


if os.getenv("ENABLE_WEBRTC") == "1":
    from app import webrtc

    webrtc.mount(app, current_tenants)


def public_base(request: Request) -> str:
    return os.getenv("PUBLIC_BASE_URL") or f"https://{request.headers.get('host')}"


async def _params(request: Request) -> dict:
    if request.method == "POST":
        form = await request.form()
        return {k: str(v) for k, v in form.items()}
    return dict(request.query_params)


@app.get("/health")
async def health():
    body = {"ok": True, "agents": len(await current_tenants())}  # a count only: slugs would list our customers
    phone = os.getenv("DEMO_PHONE_NUMBER")  # public on purpose: the demo page shows it only while this bot answers
    return {**body, "phone": phone} if phone else body


@app.get("/menu/{voice}/{lang}.wav")
async def menu_prompt(voice: str, lang: str):
    """One line of the language menu, for Plivo to play. Fixed text, synthesised once per process."""
    if lang not in MENU or voice not in tiny_tts.VOICES:
        raise HTTPException(status_code=404)
    return Response(await asyncio.to_thread(tiny_tts.wav_8k, lang, voice, MENU[lang]), media_type="audio/wav")


@app.api_route("/answer/menu", methods=["GET", "POST"])
@app.api_route("/answer", methods=["GET", "POST"])
async def answer(request: Request):
    p = await _params(request)
    if os.getenv("VALIDATE_PLIVO_SIGNATURE", "1") == "1":
        url = f"{public_base(request)}{request.url.path}"
        ok = plivo_xml.signature_valid(
            url,
            request.headers.get("X-Plivo-Signature-V3-Nonce", ""),
            request.headers.get("X-Plivo-Signature-V3", ""),
            os.getenv("PLIVO_AUTH_TOKEN", ""),
            p if request.method == "POST" else None,
        )
        if not ok:
            logger.warning("rejected /answer: bad Plivo signature")
            raise HTTPException(status_code=403, detail="invalid signature")

    if p.get("Event") == "Hangup":  # the Plivo application's hangup URL is this one too: nothing to answer
        return Response('<?xml version="1.0" encoding="UTF-8"?><Response/>', media_type=XML)
    to, caller, call_uuid = p.get("To", ""), p.get("From", ""), p.get("CallUUID", "")
    if missing := missing_config():
        logger.error(f"refused call {call_uuid}: missing env {', '.join(missing)}")
        return Response(plivo_xml.speak_xml("This number is not in service. Thank you."), media_type=XML)
    tenant = tenant_for_number(await current_tenants(), to)
    if tenant is None:
        return Response(plivo_xml.speak_xml("This number is not in service. Thank you."), media_type=XML)

    allowed, reason = guard.check(caller)
    if not allowed:
        logger.info(f"refused call {call_uuid}: {reason}")
        return Response(plivo_xml.speak_xml("Sorry, we are unable to take your call right now. Please try again later."), media_type=XML)

    digits = "".join(c for c in caller if c.isdigit())
    chosen = dict(zip("123", LANGS)).get(p.get("Digits", ""), "")
    token = plivo_xml.make_token(token_secret(), tenant.id, store.caller_hash(caller), digits[-4:], call_uuid, lang=chosen)
    stream = plivo_xml.ws_url(public_base(request), token)
    if request.url.path == "/answer" and all(tiny_tts.available(lang) for lang in LANGS):
        base = public_base(request)
        prompts = [f"{base}/menu/{tenant.voice}/{lang}.wav" for lang in LANGS]
        return Response(plivo_xml.menu_xml(f"{base}/answer/menu", prompts, stream), media_type=XML)
    return Response(plivo_xml.stream_xml(stream), media_type=XML)


def token_secret() -> str:
    return os.getenv("STREAM_TOKEN_SECRET") or os.getenv("PLIVO_AUTH_TOKEN", "")


@app.websocket("/ws/{token}")
async def ws(websocket: WebSocket, token: str):
    secret = token_secret()
    claims = plivo_xml.read_token(secret, token) if secret else None  # an empty key would let anyone sign a token
    tenant = (await current_tenants()).get(claims["t"]) if claims else None
    if tenant is None:
        logger.warning("rejecting stream: bad or expired token")
        await websocket.close(code=1008)
        return
    await websocket.accept()
    from pipecat.runner.utils import parse_telephony_websocket

    transport_type, data = await parse_telephony_websocket(websocket)
    if transport_type != "plivo":
        await websocket.close(code=1008)
        return
    from app.bot import plivo_transport, run_bot

    call_id = data.get("call_id") or claims["u"]
    tenant = replace(tenant, default_language=claims.get("g") or tenant.default_language, fixed_language=True)
    await run_bot(plivo_transport(websocket, data["stream_id"], call_id), call_id, tenant, claims["c"], claims["l"], phone=True)


def _auth(request: Request) -> None:
    token = os.getenv("DASHBOARD_TOKEN", "")
    given = request.headers.get("authorization", "").removeprefix("Bearer ")  # header only: a query-string token ends up in logs
    if not token or not hmac.compare_digest(token.encode(), given.encode()):
        raise HTTPException(status_code=401, detail="unauthorized")


@app.get("/api/calls")
async def api_calls(request: Request):
    _auth(request)
    return store.recent_calls()


@app.get("/api/bookings")
async def api_bookings(request: Request):
    _auth(request)
    return store.recent_bookings()


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard():
    # no data in the page itself: it reads the token from the URL fragment (never sent to servers) and calls the APIs with it
    return HTMLResponse((Path(__file__).parent / "dashboard.html").read_text(encoding="utf-8"))
