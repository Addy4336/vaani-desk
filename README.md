# VaaniDesk

A phone receptionist for small Indian businesses that talks in **Gujarati, Hindi and English, switching mid-sentence**.
Callers dial the business's own number; the agent answers FAQs and books appointments. Built on Plivo audio streaming + Pipecat.

## What makes it production-shaped
- **One server, many businesses:** the dialled number picks the tenant (`tenants.yaml`: hours, services, free slots, FAQs, greetings).
- **Gujarati/Hindi/English with automatic language detection** (Sarvam saaras STT, bulbul TTS), and per-call language-mix stats.
- **Code-enforced confirm gate:** the LLM can only *propose* a booking. Confirmation needs the hash-bound token AND a real caller turn after the proposal. Double-booking is blocked by a database unique constraint.
- **Spend guard** for a prepaid balance: per-call time limit, per-caller daily limit, daily minute cap. Refusals happen before a stream opens.
- **Security:** Plivo X-Plivo-Signature-V3 validation on /answer; the websocket path carries a signed, 120-second token, so /ws cannot be used directly; callers stored hashed (+ last 4 digits); dashboard behind a token; config text sanitised before entering the prompt.
- **Dashboard** (`/dashboard?token=...`): calls, minutes, bookings, language mix.
- Tests: `pytest` (38 tests). Docker + Render blueprint included.

## Status (honest)
Built and unit-tested offline. NOT yet run on a real call: needs Plivo login, a number (India KYC), and Sarvam/Groq keys.
Latency and call-quality numbers will be added after the first real calls.

## Credits
- Voice: [Indic Tiny TTS](https://huggingface.co/sulabhkatiyar/indic-tiny-tts-gujarati) by sulabhkatiyar (CC-BY-4.0), trained on the AI4Bharat Rasa dataset (CC-BY-4.0).
- Speech recognition: Deepgram Nova-3 (default dev setup), Azure Speech, or Sarvam saaras.

## Run locally
```
uv venv .venv && uv pip install --python .venv/Scripts/python.exe -r requirements.txt
copy .env.example .env      # fill in with an editor
.venv\Scripts\python -m pytest -q
.venv\Scripts\uvicorn app.main:app --port 8000
ngrok http 8000             # set PUBLIC_BASE_URL to the https URL
```

## Checks
GitHub Actions, free tier (`.github/workflows/`):
- `ci.yml`, on every push and pull request: `py` runs `pytest -q` with fake keys (no provider is called); `web` runs `npm ci`, `npx next typegen && npx tsc --noEmit`, `npm run lint`, `npm test` (Vitest, pure functions in `web/lib/*.test.ts`) and `npm run build`. The five tiny-TTS tests are skipped in CI because the voices in `data/models/` are not in the repo; run them locally.
- `keepalive.yml`, daily and by hand: one read of `agents` so the free Supabase project is not paused. Add two repository secrets (Settings → Secrets and variables → Actions): `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` (the publishable key, never the service-role key). GitHub stops scheduled runs after 60 days without repo activity; re-enable it in the Actions tab.

Run the web checks locally from `web/`: `npm test`, `npx tsc --noEmit`, `npm run lint`.
Plivo application answer URL: `https://<host>/answer` (POST). Put the rented number in `tenants.yaml` (digits only).
