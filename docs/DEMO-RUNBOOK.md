# Demo runbook: bot on the laptop, ngrok tunnel, Cloudflare TURN (₹0)

Why this shape: docs/BOT-HOSTING.md. The site is on Vercel; the bot runs on this laptop and is reached through a fixed ngrok address. Everything below is free and needs no card.

## One-time setup
1. **ngrok:** free account, install ngrok, run `ngrok config add-authtoken <token>` yourself. In the dashboard, Domains, create the free static domain (like `name-123.ngrok-free.app`). Put the name (no `https://`) in `NGROK_DOMAIN` in your shell profile or `.env`.
2. **Cloudflare TURN:** free account, Realtime, TURN, create a key. Copy the Key ID and the API token into `.env` as `CF_TURN_KEY_ID` and `CF_TURN_API_TOKEN`. Leave both empty to use public STUN only (calls may fail behind strict NATs).
3. **`.env`:** also `TRUST_PROXY=1`, `TRUSTED_PROXY_HOPS=2` (Vercel, then ngrok), `ENABLE_WEBRTC=1`, `PUBLIC_BASE_URL=https://<NGROK_DOMAIN>`, plus the existing provider keys and `CALLER_HASH_SALT`, `STREAM_TOKEN_SECRET`.
4. **Vercel:** set `BOT_URL=https://<NGROK_DOMAIN>` and redeploy once. It is read at build time; the address never changes, so no further redeploys.
5. **Confirm the hop count** (once, uses no paid service): start the bot with `ECHO=1`, make one browser call from a phone on mobile data through the Vercel `/try` page, and read the uvicorn log. The bot's rate limit key is the visitor's address: add a temporary `logger.info(request.headers.get("x-forwarded-for"))` in `client_ip`, or check with `curl -s https://<site>/bot/health` plus a proxy log. The visitor's own public address (see what-is-my-ip on the phone) must be the second entry from the right. If the header ends with the visitor's address, use `TRUSTED_PROXY_HOPS=1`; if it ends with Vercel's, then the visitor, use 2. Remove the log line after. (BOT-HOSTING.md, "Cheapest tests" 3.)

## 15 minutes before an interview
- [ ] Laptop on power, sleep disabled, on a stable network.
- [ ] `powershell -File scripts\demo-up.ps1`. It waits for the bot, starts ngrok, checks `/health` locally and through the tunnel, and prints the `BOT_URL`.
- [ ] Open the Vercel `/try` page in a private window: it should say the bot is up (not "offline").
- [ ] One 30-second browser call in Gujarati from the site; then one from a phone on mobile data.
- [ ] If the call connects but you hear nothing: check `CF_TURN_*` in `.env` and the bot log for "Cloudflare TURN unavailable".
- [ ] Fallback ready: the recorded demo video.

## Shutdown
Ctrl+C in the script's window stops the bot and ngrok. The `/try` page then shows "bot offline" within 4 s. Nothing else to undo; Vercel keeps `BOT_URL`.

## Limits
ngrok free: 1 GB out and 20,000 requests a month. Cloudflare TURN free: 1,000 GB a month. Both far above demo use.
