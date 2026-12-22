# VaaniDesk architecture

How a call reaches the voice pipeline, what happens during it, and where configuration comes from. For threat model and limits see [SECURITY.md](SECURITY.md).

## Overview

```mermaid
flowchart LR
  subgraph Callers
    B[Browser<br/>web app /try]
    P[Phone caller]
  end

  subgraph Web["Next.js web app (web/)"]
    PX["/bot/* proxy<br/>(proxy.ts)"]
    UI[Agent builder,<br/>calls, bookings]
  end

  PL[Plivo]

  subgraph Bot["FastAPI bot (app/)"]
    OF["POST /start, /api/offer<br/>(app/webrtc.py)"]
    AN["POST /answer<br/>signature check + spend guard"]
    WS["WS /ws/{token}<br/>signed 120 s token"]
    subgraph Pipe["Pipecat pipeline, one per call (app/bot.py)"]
      T_IN[transport in] --> STT[STT] --> UA[user aggregator<br/>Silero VAD] --> LLM["LLM + tools<br/>get_free_slots, propose_booking,<br/>confirm_booking"] --> TTS[TTS] --> T_OUT[transport out]
    end
  end

  subgraph SB["Supabase Postgres (RLS on every table)"]
    ORG[organisations]
    MEM[org_members]
    AG[agents]
    PR[phone_routes]
    CA[calls]
    BK[bookings]
  end

  B -- WebRTC offer --> PX --> OF -- SmallWebRTC --> T_IN
  P --> PL -- "answer URL" --> AN -- "Stream XML with /ws/{token}" --> PL
  PL -- "mu-law 8 kHz audio" --> WS --> T_IN
  UI -- "user session, RLS" --> SB
  Bot -- "service-role key: read agents, phone_routes;<br/>write calls, bookings" --> SB
```

The browser and the phone use the same `run_bot` pipeline; only the transport (SmallWebRTC at 16 kHz vs Plivo websocket at 8 kHz) and the TTS choice differ (`PHONE_TTS=koyal` applies to phone calls only).

## Routes (bot)

| Route | Defined in | Purpose |
| --- | --- | --- |
| `GET/POST /answer` | `app/main.py` | Plivo asks what to do with a call. Checks the Plivo V3 signature, picks the agent by dialled number, runs the spend guard, returns `<Stream>` XML or a spoken refusal. |
| `WS /ws/{token}` | `app/main.py` | Plivo audio stream. Rejected (close 1008) unless the token verifies and names a known agent. |
| `GET /health` | `app/main.py` | Liveness plus agent count. |
| `GET /api/calls`, `/api/bookings`, `/dashboard` | `app/main.py` | Built-in dashboard, `Authorization: Bearer DASHBOARD_TOKEN`. |
| `POST /start`, `POST/PATCH /api/offer`, `/sessions/{id}/api/offer` | `app/webrtc.py` | Browser WebRTC session (only when `ENABLE_WEBRTC=1`). Rate limited per IP, capped sessions, spend guard keyed `web:<ip>`. |
| `POST /api/say` | `app/webrtc.py` | Voice preview with Tiny TTS for the builder. Rate limited, 300 chars max. |
| `/client` | `app/webrtc.py` | Pipecat's prebuilt test page. |

## Call lifecycle (phone)

1. **Ring.** Plivo POSTs to `/answer`. If `VALIDATE_PLIVO_SIGNATURE=1` (default) a bad `X-Plivo-Signature-V3` gets 403.
2. **Route.** `tenant_for_number` maps the dialled number to an agent. Unknown number or missing env: a short spoken "not in service".
3. **Spend guard** (`app/guard.py`), before any stream opens:
   - per-caller daily call limit (`MAX_CALLS_PER_CALLER_PER_DAY`, default 3; skipped for hidden numbers so they do not block each other),
   - daily minute cap (`DAILY_MINUTES_CAP` for phone, `DAILY_WEB_MINUTES_CAP` for browser), counting calls still open at `MAX_CALL_SECONDS`.
   A refusal is spoken XML, so it costs only the ring.
4. **Token.** `/answer` returns `<Stream>` pointing at `/ws/{token}`. The token carries agent id, caller HMAC, last 4 digits and call UUID, signed with HMAC-SHA256 under `STREAM_TOKEN_SECRET` (falls back to `PLIVO_AUTH_TOKEN`), valid 120 s.
5. **Pipeline.** `run_bot` records the call start (local SQLite + Supabase `calls`), speaks the written greeting without the LLM, and mutes the caller until it finishes so echo cannot cut it off. A caller's turn ends after a 0.8 s pause.
6. **Language.** Every caller turn goes to `CallLanguage` (`app/lang.py`). The call's language changes only after two substantive turns in a row in another language; acknowledgements like "ok" do not count. Read-backs and confirmations are spoken in the call's language, whatever the LLM passes.
7. **Booking: the confirm gate** (`app/gate.py`, `app/tools.py`):
   - `get_free_slots` returns open slots for a day.
   - `propose_booking` stores the details and returns a token that is a hash of exactly those details; the read-back text is spoken straight to TTS.
   - `confirm_booking` succeeds only with the matching token **and** at least one caller turn after the proposal. A new proposal replaces the old one, so details cannot be swapped after the caller said yes.
   - The insert hits `unique (agent_slug, day, slot)` in `bookings`, so two calls cannot take the same slot.
8. **Hard stop.** After `MAX_CALL_SECONDS` (default 300) the bot queues an end frame, then cancels 10 s later if a provider call is stuck.
9. **Record.** On hang-up the call row gets duration, outcome (`booked`, `timeout` or `answered`), per-language turn counts and the transcript.

The browser path differs at steps 1 to 4: `/api/offer` checks the per-IP hourly limit (`OFFER_LIMIT_PER_HOUR`, default 6), the spend guard keyed `web:<ip>`, and `MAX_WEB_SESSIONS` (default 3), then starts the same `run_bot`.

## Data model (Supabase)

| Table | Holds | RLS for signed-in users |
| --- | --- | --- |
| `organisations` | A business account | Members read and rename their own |
| `org_members` | User to organisation | Users read their own memberships |
| `agents` | Slug + JSON config (hours, services, slots, FAQs, greetings, voice) | Members read, add, edit, delete their organisation's; max 10 per organisation, config under 20 KB |
| `phone_routes` | Dialled number to agent | Members read their own numbers |
| `calls` | Channel, last 4 digits, timing, outcome, languages, transcript | Members read their own |
| `bookings` | Day, slot, name, service; unique per agent, day and slot | Members read their own |

Migrations: `supabase/migrations/`. The bot uses the service-role key and runs only on the server.

## Where configuration comes from

| What | Source |
| --- | --- |
| Agents and number routing | Supabase `agents` + `phone_routes` when `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` are set, cached 10 s (a builder edit reaches the next call within that); otherwise `tenants.yaml` (`TENANTS_FILE`). On a Supabase error the last good copy is kept. |
| Speech and LLM vendors | Env: `VOICE_PROVIDERS` (`sarvam`, `google`, `azure`), with `STT_PROVIDER=deepgram`, `TTS_PROVIDER=tiny`, `LLM_PROVIDER=gemini`, `PHONE_TTS=koyal` as overrides. A typo fails loudly instead of falling back to a paid vendor. |
| Limits | Env: `MAX_CALL_SECONDS`, `MAX_CALLS_PER_CALLER_PER_DAY`, `DAILY_MINUTES_CAP`, `DAILY_WEB_MINUTES_CAP`, `OFFER_LIMIT_PER_HOUR`, `SAY_LIMIT_PER_HOUR`, `MAX_WEB_SESSIONS`. |
| Secrets | Env only (`.env` locally, Render dashboard in deploy): Plivo, provider keys, `CALLER_HASH_SALT`, `STREAM_TOKEN_SECRET`, `DASHBOARD_TOKEN`, `BOT_PROXY_SECRET`. See `.env.example`. |
| Web app | `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `BOT_URL` (target of the `/bot` proxy), `BOT_PROXY_SECRET` (server-only; the same value as on the bot). |
