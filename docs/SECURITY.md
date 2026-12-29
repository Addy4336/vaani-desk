# Security notes

What protects the public paths today, and what does not.

## Protected
- `/api/offer` (browser call): per-IP rate limit (`OFFER_LIMIT_PER_HOUR`, default 6), cap on simultaneous browser calls (`MAX_WEB_SESSIONS`, default 3), and the daily spend guard.
- A booking made on a browser call is labelled as a test and never takes a slot, so a visitor cannot fill a business's calendar. It still appears in that business's list.
- `/api/say` (voice preview): per-IP rate limit (`SAY_LIMIT_PER_HOUR`, default 60) and at most 2 renders at once.
- Plivo webhooks: V3 signature check (`VALIDATE_PLIVO_SIGNATURE=1`); the audio stream token is signed with `STREAM_TOKEN_SECRET` (or the Plivo auth token) and the bot refuses an empty key.
- Caller numbers are stored only as an HMAC-SHA256 hash keyed by `CALLER_HASH_SALT`; the bot will not start without a salt unless `APP_ENV` is `dev` or `test`.
- Dashboard API takes the token in the `Authorization: Bearer` header only. `/docs` and `/openapi.json` are off unless `APP_ENV=dev`.
- Supabase: row-level security on every table; the service-role key exists only in the bot's environment, never in `web/`. Migration `20261213000000_limits.sql` caps an agent config at 20 KB and an organisation at 10 agents.
- Transcripts are stored in the `calls` table (needed for the call history) but are not written to logs at the default `LOG_LEVEL=INFO`, which carries lengths and language labels only. `LOG_LEVEL=DEBUG` turns on Pipecat's lines, which include what was said.

- Starting a browser call: Cloudflare Turnstile. The web proxy (`web/proxy.ts`) verifies the `x-turnstile-token` header on `POST /bot/api/offer` (and the `/sessions/{id}/` form) with `TURNSTILE_SECRET_KEY` and answers 403 `{"reason":"captcha"}` without forwarding when it is missing or fails; the token is stripped before the bot. Off while `TURNSTILE_SECRET_KEY` is unset. It guards only the proxy: a script that knows the bot's own address (`BOT_URL`) can still post an offer there directly.

## Not protected yet
- Visitor address: the web app's `/bot` proxy (`web/proxy.ts`) sends the visitor's IP in `x-vaani-client-ip` plus `x-vaani-proxy-secret`. The bot trusts that IP only when the secret equals its `BOT_PROXY_SECRET` (constant-time compare); the proxy strips any copies a visitor sends. Without a matching secret (or with none set) the bot uses the address uvicorn or ngrok reports, which a caller cannot forge, so every visitor behind the tunnel shares one rate limit. Keep the secret server-only, never `NEXT_PUBLIC`.
- `GET /api/ice` (TURN credentials for the browser) is rate limited per IP (`ICE_LIMIT_PER_HOUR`, default 60). Credentials live 10 minutes (`ICE_TTL`), so a leaked set expires fast. `CF_TURN_API_TOKEN` stays on the bot; only the short-lived credentials reach the browser.
- Browser calls share one daily call limit per IP; behind the proxy without a matching `BOT_PROXY_SECRET` everyone looks like one IP.
- No dependency audit (`pip-audit`, `npm audit`) and no security headers/CSP in `web/next.config.ts`.
- Old stored caller hashes do not match the HMAC hashes, so per-caller daily counts reset once after upgrading.

## Known dependency advisories (checked 2026-12-17)
- `uvx pip-audit` on the bot's environment: 42 advisories, all in `pillow` 12.3.0, fixed only in 13.0.0. Pillow is not ours: Pipecat 1.12 pulls it in and pins `Pillow<13`, so it cannot be bumped until Pipecat allows it. The bot passes only audio and text through Pipecat; no request can supply an image. Re-run the audit when Pipecat is upgraded.
- `web/`: `npm audit --omit=dev` reported 0 vulnerabilities on 2026-12-14.
