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
- With `TRUST_PROXY=1` the bot uses the **last** `X-Forwarded-For` hop, which assumes exactly one proxy in front of it. Behind two proxies (for example Vercel, then a tunnel) that hop is the first proxy's address, so all visitors would share one rate limit; see docs/BOT-HOSTING.md, change 4. Leave it off when the bot is reachable directly.
- Browser calls share one daily call limit per IP; behind a proxy without `TRUST_PROXY=1` everyone looks like one IP.
- No dependency audit (`pip-audit`, `npm audit`) and no security headers/CSP in `web/next.config.ts`.
- Old stored caller hashes do not match the HMAC hashes, so per-caller daily counts reset once after upgrading.

## Known dependency advisories (checked 2026-12-17)
- `uvx pip-audit` on the bot's environment: 42 advisories, all in `pillow` 12.3.0, fixed only in 13.0.0. Pillow is not ours: Pipecat 1.12 pulls it in and pins `Pillow<13`, so it cannot be bumped until Pipecat allows it. The bot passes only audio and text through Pipecat; no request can supply an image. Re-run the audit when Pipecat is upgraded.
- `web/`: `npm audit --omit=dev` reported 0 vulnerabilities on 2026-12-14.
