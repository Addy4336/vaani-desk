# VaaniDesk

**An AI phone receptionist for small Indian businesses that answers in Gujarati, Hindi and English and books appointments.**

## Try it
Live demo: coming soon

Until then, run it locally (below) and open the web app's `/try` page for a browser test call.

## What it does
- A caller dials the business's number. The agent answers questions from the business's FAQs, offers free slots and books an appointment.
- The same agent runs in the browser (WebRTC) for a test call, with no phone line needed.
- Owners sign in to a Next.js web app to set up agents (hours, services, slots, FAQs, greetings in three languages) and to see calls, transcripts and bookings.
- One server handles many businesses: the dialled number picks the agent (`phone_routes` in Supabase, or `tenants.yaml` when Supabase is not configured).

## Key engineering decisions
| Decision | Why |
| --- | --- |
| **Confirm gate in code** (`app/gate.py`) | The LLM can only *propose* a booking; confirming needs a token bound to the exact details and a real caller turn after the read-back, so a model mistake cannot book on its own. |
| **Double-booking blocked by the database** | A `unique (agent_slug, day, slot)` constraint on `bookings` holds even if two calls race. |
| **Mid-call language tracking** (`app/lang.py`, `CallLanguage`) | The call's language moves only after two substantive caller turns in a row in another language, so one English word or an "ok" does not flip the read-back language. |
| **Spend guard** (`app/guard.py`) | Per-caller daily call limit, daily minute caps (phone and browser counted apart) and a hard per-call time limit protect a prepaid balance; refusals happen in `/answer` before any audio stream opens, so a refused call costs only the ring. |
| **Signed websocket tokens + Plivo signature check** (`app/plivo_xml.py`) | `/answer` rejects requests without a valid `X-Plivo-Signature-V3`, and the stream URL `/ws/{token}` carries an HMAC-signed token valid for 120 s, so nobody can open a paid pipeline by connecting directly. |
| **Caller numbers hashed with HMAC** (`app/store.py`) | Only a salted HMAC-SHA256 and the last 4 digits are stored; the server refuses to start without `CALLER_HASH_SALT` outside dev, because a public salt would make 10-digit numbers reversible. |
| **Supabase row-level security** (`supabase/migrations/`) | Every table has RLS on; members read only their own organisation's agents, numbers, calls and bookings. The bot writes with the service-role key server-side. |
| **Rate limits on the browser endpoints** (`app/webrtc.py`) | `/api/offer` and `/api/say` are unauthenticated, so they are limited per client IP per hour, concurrent browser sessions are capped, and browser calls pass the same spend guard. |
| **Signup abuse limits in SQL** | Max 10 agents per organisation and a 20 KB config cap, because the bot re-reads every agent config every 10 s. |

More in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/SECURITY.md](docs/SECURITY.md).

## Stack
| Layer | Choice |
| --- | --- |
| Telephony | Plivo audio streaming (Indian number, mu-law 8 kHz) |
| Voice pipeline | Pipecat (Python), Silero VAD, FastAPI |
| Speech-to-text | Deepgram Nova-3 in the running setup; Sarvam saaras:v3, Google or Azure are one setting away (`app/services.py`) |
| LLM | Gemini `gemini-3.5-flash-lite` in the running setup (Groq `openai/gpt-oss-120b` also supported), with tool calls for slots and bookings |
| Text-to-speech | Indic Tiny TTS in the running setup (open source, on the server's CPU), Plivo Koyal (phone only), Sarvam bulbul:v3, Google or Azure |
| Browser calls | Pipecat SmallWebRTC, proxied through the Next.js app at `/bot` |
| Web app | Next.js 16, React 19, shadcn/ui, Supabase Auth |
| Data | Supabase Postgres with RLS; local SQLite for the spend guard and call log |
| Deploy | Dockerfile and Render blueprint (`render.yaml`) |

## Status
- **Real phone calls work** on a Plivo India number, in Gujarati, Hindi and English.
- Browser test calls run the same pipeline.
- **No published latency or call-quality numbers yet.** They will be added once measured.
- No hosted demo yet.
- Known shortcuts are marked `shortcut:` in the code, for example the in-memory per-IP rate limit (per process, resets on restart) and a fixed 0.8 s pause to end a caller's turn.

## Run locally
Bot (Python 3.12, from the repo root):
```
uv venv .venv && uv pip install --python .venv/Scripts/python.exe -r requirements.txt
copy .env.example .env      # fill in with an editor; never paste keys into chat
.venv\Scripts\python -m pytest -q
.venv\Scripts\uvicorn app.main:app --port 8000
ngrok http 8000             # set PUBLIC_BASE_URL to the https URL
```
Set `ENABLE_WEBRTC=1` for browser calls. For phone calls, point the Plivo application's answer URL at `https://<host>/answer` (POST) and map the number to an agent (Supabase `phone_routes`, or `tenants.yaml`, digits only).

Web app (from `web/`, needs `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`; `BOT_URL` defaults to `http://localhost:8000`):
```
npm ci
npm run dev
```

## Checks
GitHub Actions on every push and pull request (`.github/workflows/ci.yml`):
- `py`: `pytest -q` with fake keys; every provider is stubbed, nothing is called or billed. 96 tests are collected; 5 Tiny TTS tests are deselected in CI because the ONNX voices in `data/models/` are not in the repo.
- `web`: `npm ci`, `npx next typegen && npx tsc --noEmit`, `npm run lint`, `npm test` (Vitest, 22 tests on `web/lib/*.test.ts`), `npm run build`.

`keepalive.yml` runs daily and reads `agents` once so the free Supabase project is not paused. It needs repository secrets `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` (the publishable key, never the service-role key).

## Credits
- Voice: [Indic Tiny TTS](https://huggingface.co/sulabhkatiyar/indic-tiny-tts-gujarati) by sulabhkatiyar (CC-BY-4.0), trained on the AI4Bharat Rasa dataset (CC-BY-4.0).
- Speech recognition: Deepgram Nova-3 (running setup); Azure Speech and Sarvam saaras are supported.
