"""Plivo answer XML and request-signature validation (X-Plivo-Signature-V3)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from xml.sax.saxutils import escape, quoteattr


def menu_xml(action_url: str, prompt_urls: list[str], ws_url: str) -> str:
    """Press a key for the language; with no press the call goes on to the stream in the agent's own language."""
    # executionTimeout may count the playback too, so it covers the three prompts (about 6 s) and time to press
    plays = "".join(f"<Play>{escape(u)}</Play>" for u in prompt_urls)
    stream = stream_xml(ws_url).split("<Response>", 1)[1]
    return (
        '<?xml version="1.0" encoding="UTF-8"?><Response>'
        f'<GetInput action={quoteattr(action_url)} method="POST" inputType="dtmf" numDigits="1" executionTimeout="12">{plays}</GetInput>'
        + stream
    )


def stream_xml(ws_url: str) -> str:
    """Bidirectional stream, 8 kHz mu-law. The URL carries a signed, short-lived call token."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?><Response>'
        '<Stream bidirectional="true" keepCallAlive="true" contentType="audio/x-mulaw;rate=8000">'
        f"{escape(ws_url)}</Stream></Response>"
    )


def make_token(secret: str, tenant: str, caller_hash: str, caller_tail: str, call_uuid: str, ttl: int = 120, now: float | None = None, lang: str = "") -> str:
    """Signed call token for the websocket path: only /answer can mint one, so /ws cannot be used directly."""
    payload = base64.urlsafe_b64encode(json.dumps({"t": tenant, "c": caller_hash, "l": caller_tail, "u": call_uuid, "e": int((now or time.time()) + ttl), **({"g": lang} if lang else {})}).encode()).decode().rstrip("=")
    sig = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{payload}.{sig}"


def read_token(secret: str, token: str, now: float | None = None) -> dict | None:
    try:
        payload, sig = token.rsplit(".", 1)
        good = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(sig, good):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return data if data["e"] >= (now or time.time()) else None
    except Exception:
        return None


def speak_xml(text: str, language: str = "en-IN") -> str:
    """Used for polite refusals (over the limit, unknown number) so the caller hears a reason."""
    return f'<?xml version="1.0" encoding="UTF-8"?><Response><Speak language={quoteattr(language)}>{escape(text)}</Speak><Hangup/></Response>'


def ws_url(base_url: str, token: str) -> str:
    host = base_url.split("://", 1)[-1].rstrip("/")
    return f"wss://{host}/ws/{token}"


def signature_valid(url: str, nonce: str, signature: str, auth_token: str, post_params: dict | None = None) -> bool:
    """Validate with Plivo's own SDK helper so the algorithm always matches the platform."""
    if not (nonce and signature and auth_token):
        return False
    try:
        import plivo

        return bool(plivo.utils.validate_v3_signature("POST" if post_params is not None else "GET", url, nonce, auth_token, signature, post_params or {}))
    except Exception:
        return False
