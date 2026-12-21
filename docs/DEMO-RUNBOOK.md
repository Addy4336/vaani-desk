# Demo runbook: bot on the laptop, ngrok tunnel, Cloudflare TURN (₹0)

Why this shape: docs/BOT-HOSTING.md. The site is on Vercel; the bot runs on this laptop and is reached through a fixed ngrok address. ngrok is free and needs no card. Cloudflare TURN is optional: activating Realtime asks for a card (usage-based, 1,000 GB a month free), so we start without it.

## One-time setup
1. **ngrok:** free account, install ngrok, run `ngrok config add-authtoken <token>` yourself. In the dashboard, Domains, create the free static domain (like `name-123.ngrok-free.app`). Put the name (no `https://`) in `NGROK_DOMAIN` in your shell profile or `.env` (the script reads that one line from `.env` if the shell has none).
2. **Cloudflare TURN (optional, skip at first; asks for a card to activate Realtime):** account, Realtime, TURN, create a key. Copy the Key ID and the API token into `.env` as `CF_TURN_KEY_ID` and `CF_TURN_API_TOKEN`. Leave both empty to use public STUN only (calls may fail behind strict NATs).
3. **`.env`:** also `ENABLE_WEBRTC=1` (`PUBLIC_BASE_URL` is set by `scripts/demo-up.ps1` from `NGROK_DOMAIN`), plus the existing provider keys and `CALLER_HASH_SALT`, `STREAM_TOKEN_SECRET`.
4. **Proxy secret:** generate a random string once (`[Convert]::ToBase64String((1..32 | % {Get-Random -Max 256}) -as [byte[]])` in PowerShell), set the same `BOT_PROXY_SECRET` in root `.env` and in Vercel env vars, then redeploy. Server-only, never `NEXT_PUBLIC`. `scripts/demo-up.ps1` warns if it is missing from `.env`.
5. **Vercel:** set `BOT_URL=https://<NGROK_DOMAIN>` and redeploy once. The address never changes, so no further redeploys.
6. **Turnstile (free bot check before a call):** Cloudflare dashboard, Turnstile, add a widget for the Vercel domain and `localhost`. In Vercel set the site key as `NEXT_PUBLIC_TURNSTILE_SITE_KEY` and the secret as `TURNSTILE_SECRET_KEY` (server-only, never `NEXT_PUBLIC`), then redeploy. Leave both unset to turn the check off. For local dev, Cloudflare's published always-pass test keys work in `web/.env.local`: site key `1x00000000000000000000AA`, secret `1x0000000000000000000000000000000AA`.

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
ngrok free: 1 GB out and 20,000 requests a month. Cloudflare TURN free: 1,000 GB a month. Both far above demo use (Cloudflare only if you enable it).
