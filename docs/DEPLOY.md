# Deploying the web app to Vercel (Hobby, free)

The Next.js app in `web/` deploys on its own. The voice bot can be offline: the site, sign-in and agent editing
work without it; only test calls and voice previews need it.

## 1. Before you start

- The Supabase project exists, its migrations in `supabase/migrations/` are applied, and you can sign in locally.
- The code is pushed to GitHub on the branch you want live (Vercel builds `main` as Production by default).

## 2. Vercel click-path

1. vercel.com, sign in with GitHub, **Add New... > Project**.
2. **Import Git Repository**: pick this repo (grant the Vercel GitHub app access to it if it is not listed).
3. **Configure Project**:
   - **Root Directory**: click **Edit**, choose `web`.
   - **Framework Preset**: Next.js (auto-detected once the root is `web`).
   - Build / Output / Install commands: leave the defaults.
4. **Environment Variables** (add each for Production and Preview):

   | Name | Value comes from | Required |
   | ---- | ---------------- | -------- |
   | `NEXT_PUBLIC_SUPABASE_URL` | Supabase dashboard > Project Settings > Data API > Project URL (`https://<ref>.supabase.co`) | yes |
   | `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Supabase dashboard > Project Settings > API Keys > Publishable key (`sb_publishable_...`) | yes |
   | `BOT_URL` | The public https address of the voice bot, no trailing slash. Leave it out while the bot is not hosted. | no |
   | `BOT_PROXY_SECRET` | A long random string, the same value as `BOT_PROXY_SECRET` on the bot. Server-only: never `NEXT_PUBLIC`. Without it the bot rate-limits all visitors as one. | with `BOT_URL` |

   Never put the Supabase secret / service-role key here; the web app does not use it.
5. **Deploy**. Note the domain Vercel gives you, e.g. `https://vaani-desk.vercel.app`.

The Supabase variables are read **at build time** (the Supabase URL goes into the CSP header and the client bundle).
`BOT_URL` and `BOT_PROXY_SECRET` are read per request by `web/proxy.ts`. After changing any variable, redeploy
(**Deployments > ... > Redeploy**) so it takes effect.

## 3. Supabase Auth settings

Supabase dashboard > **Authentication > URL Configuration**:

- **Site URL**: `https://<your-domain>.vercel.app`
- **Redirect URLs**: add `https://<your-domain>.vercel.app/auth/callback`. Keep `http://localhost:3000/auth/callback`
  for local work. To let Preview deployments sign in too, add `https://*-<your-vercel-team>.vercel.app/auth/callback`.

The email template (Authentication > Emails > Magic Link) already sends a 6-digit code with `{{ .Token }}`; nothing to
change there. The login page signs in with that code, so it works even if the redirect list is wrong, but the list
must still be right for any link in the email.

The dev-only `token_hash` branch in `web/app/auth/callback/route.ts` is switched off when `NODE_ENV` is
`production`, which it always is on Vercel. Nothing to do.

## 4. How BOT_URL works

The browser never talks to the bot directly. It calls `/bot/...` on the web app, and `web/proxy.ts` forwards
that to `BOT_URL/...` per request (so the bot needs no CORS and its address is not in the page). It also adds
`x-vaani-client-ip` and `x-vaani-proxy-secret` (`BOT_PROXY_SECRET`) so the bot can tell visitors apart.

- `BOT_URL` set: `/bot/health`, `/bot/api/offer`, `/bot/api/say` are proxied to the bot.
- `BOT_URL` empty or unset in a deployed build: the proxy answers every `/bot/*` request with an immediate 404,, which the UI reads as "bot offline" (the `/try` offline state is being built separately). It never falls back to localhost.
- `next dev` only: with `BOT_URL` empty it falls back to `http://localhost:8000`.

Voice-bot hosting: **not decided yet; free options to evaluate later.** When it has an https address, set
`BOT_URL` and `BOT_PROXY_SECRET` and redeploy.

## 5. Keepalive (GitHub Actions)

A free Supabase project pauses after a week without traffic. `.github/workflows/keepalive.yml` makes one tiny read a
day (03:17 UTC). It needs two repository secrets: GitHub repo > **Settings > Secrets and variables > Actions > New
repository secret**:

- `SUPABASE_URL`: same value as `NEXT_PUBLIC_SUPABASE_URL`
- `SUPABASE_PUBLISHABLE_KEY`: same value as `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`

Then **Actions > Supabase keepalive > Run workflow** once and check it goes green.

## 6. Post-deploy smoke checklist

- [ ] `/` while signed out redirects to `/login`.
- [ ] `/login`: enter your email, the 6-digit code arrives, entering it lands on `/`.
- [ ] `/agents` lists your agents; opening one loads the editor.
- [ ] `/try` loads while signed out and, with no `BOT_URL`, shows the bot-offline state instead of hanging (once that UI lands).
- [ ] `https://<domain>/bot/health` returns 404 quickly without `BOT_URL` (or `{"ok": true, ...}` from the bot with it).
- [ ] Browser devtools console on `/agents`: no CSP errors (`Refused to connect`).
- [ ] Actions > Supabase keepalive: last run green.

## 7. Rollback

Vercel > **Deployments**, pick the last good one, **... > Promote to Production** (instant, no rebuild). Env var
mistakes: fix the value, then Redeploy.
