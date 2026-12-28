# VaaniDesk

**An AI phone receptionist for small Indian businesses that answers in Gujarati, Hindi and English and books appointments.**

## Try it
**Live site:** https://vaani-desk-ten.vercel.app (the `/try` page makes a browser test call, no sign-in).

The site is hosted free on Vercel, but the voice bot runs on my laptop behind a free fixed ngrok address, so calls work only while I have it switched on. When the page says the bot is offline, that is why; a recorded demo call will be linked here. Running the bot yourself is below.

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
| **Language tracking for the read-back** (`app/lang.py`, `CallLanguage`) | The language used for the booking read-back moves only after two substantive caller turns in a row in another language, so one English word or an "ok" does not flip it. The reply language itself is chosen by the model (see Known limits). |
| **Reply rules in code** (`app/reply_guard.py`) | A reply is cut after its first question, the model's own words are dropped when it calls a booking tool (the tool speaks the exact sentence), a booking is proposed only for a time the caller chose (otherwise the free times are read out) and a name the caller gave, it is confirmed only after a yes, the closing line stays in the call's language, "booked" is said only after a booking was saved, and a promised call back or message is replaced, since nothing would deliver it. Prompts alone did not hold these on real calls. |
| **The agent ends the call, carefully** (`app/hangup.py`) | The agent's closing line starts it: after 1.5 s of quiet if the caller had said goodbye, after 5 s if not. Any word from the caller cancels it. The caller is also not listened to for the moment a booking is being saved, so it cannot be cancelled half-way. |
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
| LLM | Gemini `gemini-3.1-flash-lite`; if it gives no answer in 1 s or fails, the same request also goes to Groq's open-weight `openai/gpt-oss-120b` and the first answer wins (needs both keys). Tool calls for slots and bookings |
| Text-to-speech | Indic Tiny TTS in the running setup (open source, on the server's CPU), Plivo Koyal (phone only), Sarvam bulbul:v3, Google or Azure |
| Browser calls | Pipecat SmallWebRTC, proxied through the Next.js app at `/bot` |
| Web app | Next.js 16, React 19, shadcn/ui, Supabase Auth |
| Data | Supabase Postgres with RLS; local SQLite for the spend guard and call log |
| Deploy | Web app on Vercel (free). Bot on my laptop behind an ngrok free static domain (`scripts/demo-up.ps1`, [docs/DEMO-RUNBOOK.md](docs/DEMO-RUNBOOK.md)); a Dockerfile is included for any host in India. Why this shape: [docs/BOT-HOSTING.md](docs/BOT-HOSTING.md) |

## Status
- **Real phone calls work** on a Plivo India number, tested with real callers in Gujarati.
- **An agent works start to end in Gujarati, Hindi or English.** Each agent has one language, set in the builder; on `/try` the visitor picks it before the call. Checked with synthetic callers (price question, booking, name, read-back, yes and goodbye): over the phone websocket in all three, and in the browser with Hindi and English picked. Not yet checked with real Hindi or English callers.
- Browser test calls run the same pipeline.
- **Latency:** **median about 2.4 s** from the end of the caller's speech to the first bot audio, over 34 replies in simulated phone calls (synthetic Gujarati over the phone websocket with faint line noise, free tiers, mostly the local voice). 30 of the 34 were within 3.1 s; the worst was 4.9 s. Real phone calls add network delay. It includes the fixed 0.6 s end-of-turn pause. The LLM is the variable step, so a second model is asked when the first is slow.
- **Hosting:** the web app is always on; the bot runs only while my laptop does (a paid always-on host in India is the next step once there is a customer). Oracle's free Mumbai tier had no capacity, and the other free hosts I checked lack a card-free option with enough memory and an India location.
- Browser calls are guarded by Cloudflare Turnstile and per-IP limits; phone calls by a per-caller daily limit and a hard call-length cap.
- Known shortcuts are marked `shortcut:` in the code, for example the in-memory per-IP rate limit (per process, resets on restart) and a fixed 0.6 s pause to end a caller's turn.

## Known limits
- **Switching language mid-call works only between Hindi and English, on a Hindi agent** (two synthetic calls, one each way). Speech recognition listens in the agent's language: the Hindi setting also writes English correctly, but the Gujarati setting writes Hindi and English in Gujarati letters and mishears some of it, so a caller to a Gujarati agent should speak Gujarati. I tried forcing the language per turn with a tag; it behaved worse on real speech and was rolled back.
- Calls are in India only (an Indian number and Indian callers), and the bot must run in India for phone calls.
- Free-tier limits (for example Gemini's 15 requests a minute) cap how many calls can run at once.
- Not yet reviewed by a native Gujarati speaker.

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
- By hand, with real free-tier models: `python tests/smoke/call_eval.py` runs six scripted calls and checks the booking, question and hang-up rules (text only).
- `py`: `pytest -q` with fake keys; every provider is stubbed, nothing is called or billed. 169 tests pass locally; 5 Tiny TTS tests are deselected in CI because the ONNX voices in `data/models/` are not in the repo.
- `web`: `npm ci`, `npx next typegen && npx tsc --noEmit`, `npm run lint`, `npm test` (Vitest, 46 tests on `web/lib/*.test.ts`), `npm run build`.

`keepalive.yml` runs daily and reads `agents` once so the free Supabase project is not paused. It needs repository secrets `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` (the publishable key, never the service-role key).

## Credits
- Voice: [Indic Tiny TTS](https://huggingface.co/sulabhkatiyar/indic-tiny-tts-gujarati) by sulabhkatiyar (CC-BY-4.0), trained on the AI4Bharat Rasa dataset (CC-BY-4.0).
- Speech recognition: Deepgram Nova-3 (running setup); Azure Speech and Sarvam saaras are supported.

## License
[MIT](LICENSE). The voice model and dataset in Credits have their own licenses.
