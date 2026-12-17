# Security notes

What protects the public paths today, and what does not.

## Protected
- `/api/offer` (browser call): per-IP rate limit (`OFFER_LIMIT_PER_HOUR`, default 6), cap on simultaneous browser calls (`MAX_WEB_SESSIONS`, default 3), and the daily spend guard.
- `/api/say` (voice preview): per-IP rate limit (`SAY_LIMIT_PER_HOUR`, default 60) and at most 2 renders at once.
- Plivo webhooks: V3 signature check (`VALIDATE_PLIVO_SIGNATURE=1`); the audio stream token is signed with `STREAM_TOKEN_SECRET` (or the Plivo auth token) and the bot refuses an empty key.
- Caller numbers are stored only as an HMAC-SHA256 hash keyed by `CALLER_HASH_SALT`; the bot will not start without a salt unless `APP_ENV` is `dev` or `test`.
- Dashboard API takes the token in the `Authorization: Bearer` header only. `/docs` and `/openapi.json` are off unless `APP_ENV=dev`.
- Supabase: row-level security on every table; the service-role key exists only in the bot's environment, never in `web/`. Migration `20261213000000_limits.sql` caps an agent config at 20 KB and an organisation at 10 agents.
- Transcripts are stored in the `calls` table (needed for the call history) but are not written to logs; logs carry lengths and language labels only.

## Not protected yet
- No CAPTCHA (e.g. Cloudflare Turnstile) on the public `/try` demo; a determined script can still use up the per-IP quota from many IPs.
- With `TRUST_PROXY=1` the bot takes the visitor from `X-Forwarded-For` as the Nth entry from the right, where N is `TRUSTED_PROXY_HOPS` (default 1: one proxy in front). Each trusted proxy appends the address it saw, so entries left of the Nth are client-controlled and ignored. Vercel then a tunnel is 2. A header with fewer entries than N gives its leftmost entry. A wrong N either merges all visitors into one rate limit (too small) or lets a visitor pick their own key (too large); confirm it with the echo test in docs/DEMO-RUNBOOK.md. Leave `TRUST_PROXY` off when the bot is reachable directly.
- `GET /api/ice` (TURN credentials for the browser) is rate limited per IP (`ICE_LIMIT_PER_HOUR`, default 60). Credentials live 10 minutes (`ICE_TTL`), so a leaked set expires fast. `CF_TURN_API_TOKEN` stays on the bot; only the short-lived credentials reach the browser.
- Browser calls share one daily call limit per IP; behind a proxy without `TRUST_PROXY=1` everyone looks like one IP.
- No dependency audit (`pip-audit`, `npm audit`) and no security headers/CSP in `web/next.config.ts`.
- Old stored caller hashes do not match the HMAC hashes, so per-caller daily counts reset once after upgrading.

## Known dependency advisories (checked 2026-12-17)
- `uvx pip-audit` on the bot's environment: 42 advisories, all in `pillow` 12.3.0, fixed only in 13.0.0. Pillow is not ours: Pipecat 1.12 pulls it in and pins `Pillow<13`, so it cannot be bumped until Pipecat allows it. The bot passes only audio and text through Pipecat; no request can supply an image. Re-run the audit when Pipecat is upgraded.
- `web/`: `npm audit --omit=dev` reported 0 vulnerabilities on 2026-12-14.
