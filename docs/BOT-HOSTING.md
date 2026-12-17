# Voice-bot hosting (proposal, 2026-12-17, awaiting the owner's decision)

Goal: a recruiter opens the Vercel site and can talk to the bot in the browser. Secondary: phone calls in India during demos.
Budget: ₹0. No card, no deposit, no paid trial. Plivo credit is not touched by anything here.

The web app (Vercel) and the data (Supabase) are already covered. The voice bot (`app/`, FastAPI) is the only server code, and the only thing without a free home yet.

## What the bot needs
- HTTP for signalling (`/api/offer`, `/api/say`, `/health`), reached through the Vercel `/bot` proxy (`web/proxy.ts`).
- WebRTC media over UDP: a public UDP port, or a TURN relay.
- Phone: Plivo POSTs `/answer` and opens the websocket `/ws/{token}`. Call media must stay in India (TRAI; we saw hangup 4590 before).
- CPU: Tiny TTS (ONNX) renders on the server. Deepgram (speech to text) and Gemini (LLM) are remote.
- Model files: `data/models` is 377 MB (Gujarati 96 MB, Hindi 96 MB, English 185 MB), measured 2026-12-17. Not in git.
- RAM and CPU during a call: **not measured yet** (see "Cheapest tests").

## Options (checked December 2026)
| Option | Cost | Card | Always on | UDP / WebRTC | India | Verdict |
|---|---|---|---|---|---|---|
| Owner's laptop + ngrok fixed free address | ₹0 (electricity) | no | only while the laptop is on | needs TURN (home NAT) | yes | **primary now** |
| Laptop + Tailscale Funnel | ₹0 | no | same | needs TURN | yes | backup tunnel |
| Laptop + Cloudflare quick tunnel | ₹0 | no | same; address changes on every restart | needs TURN | yes | no: Vercel redeploy each time |
| Cloudflare named tunnel | needs a domain (est. ₹100-800/yr) | no | same | needs TURN | yes | no: needs a domain |
| Oracle Always Free A1, Mumbai (existing account) | ₹0 | card already on file | yes | public IP, open UDP | yes | **target, blocked on capacity** |
| Oracle E2.1.Micro, Mumbai | ₹0 | same | yes | yes | yes | 1 GB RAM: probably too small, measure first |
| Hugging Face Docker Space | PRO plan needed | yes | sleeps | HTTP only | no | no |
| Render / Koyeb free | ₹0 | no | sleep when idle | HTTP only | no | no: 0.1 vCPU, not India |
| Fly.io, Railway | trial / card | yes | - | - | - | no |
| GCP / AWS / Azure free tiers | card or deposit (GCP asked ₹3,000) | yes | - | yes | Mumbai | no: card rule |
| Azure for Students | ₹0 | no | until credit ends | yes | yes (unverified) | only if the owner qualifies |

TURN relay: Cloudflare Realtime TURN, free up to 1,000 GB a month, no card. One 2.5-minute call uses a few MB (estimate).

## Proposal
1. **Browser demo:** run the bot on the owner's laptop behind ngrok's fixed free address, with Cloudflare TURN. Set `BOT_URL` in Vercel once. When the laptop is off, `/try` shows the offline state (already built).
2. **Live interviews:** the same setup, started 15 minutes before. Fallback: a recorded demo video.
3. **Phone:** the laptop in India through the same ngrok address (`PUBLIC_BASE_URL`), as when the real calls worked. No new paid test calls.
4. **Always-on target:** keep trying for an Oracle A1 machine in Mumbai by hand in the console. Do not upgrade to Pay-As-You-Go. If granted: Docker on the VM, open UDP, no TURN needed, phone and browser both from India.

Honest limit: until Oracle comes through, "talk to it any time" means "while the laptop is on".

## Code changes
| # | Change | Where | Effort | Needed for |
|---|---|---|---|---|
| 1 | Bot-side TURN: with a Cloudflare TURN key set, mint short-lived credentials and pass them as `ice_servers` (Pipecat 1.12 supports `ice_servers`) | `app/webrtc.py`, `.env.example` | ~0.5 day + test | laptop, any NAT host |
| 2 | Browser STUN: `iceServers: [{ urls: "stun:stun.cloudflare.com:3478" }]` | `web/lib/use-test-call.ts` | 1 line | all paths |
| 3 | Optional browser TURN for networks that block UDP | `app/webrtc.py`, `web/lib/use-test-call.ts` | ~0.5 day | corporate Wi-Fi |
| 4 | Caller IP behind two proxies (Vercel + tunnel). **Done:** `web/proxy.ts` sends the visitor IP in `x-vaani-client-ip` with a shared `BOT_PROXY_SECRET`; the bot trusts it only with the matching secret (docs/SECURITY.md) | `app/webrtc.py`, `web/proxy.ts` | done | every hosted path |
| 5 | Models in the image (cloud only): download the `onnx/` folders from Hugging Face during the Docker build | `Dockerfile` | ~1 h | Oracle |

`BOT_URL` is read per request by `web/proxy.ts`; Vercel env changes need a redeploy, but a fixed tunnel address means it is set once.

## Cheapest tests (all ₹0)
1. RAM and CPU: during one local browser call, read the uvicorn process's peak memory and CPU in Task Manager. Decides whether E2.1.Micro (1 GB) can run it.
2. NAT check: with `ECHO=1`, a browser call from a phone on mobile data through Vercel and ngrok, with and without TURN.
3. Caller IP: with `BOT_PROXY_SECRET` set on both sides, calls from two networks get separate rate-limit counts.
4. Oracle: try to create an A1 machine (then E2.1.Micro) in the Mumbai console.

## Risks
- Laptop off means "bot offline". Leaving it on costs electricity (estimate ₹100-160/month).
- ngrok free plan: 1 GB out and 20,000 requests a month. Phone audio passes through it (~1 MB per call, estimate); browser audio does not.
- ngrok's warning page shows only for browser `GET`s; offers are `POST` and the health check runs server-side. Confirm in test 2.
- Oracle A1 capacity may never come.

## Unknowns
- Tiny TTS RAM and real-time factor.
- Whether aiortc falls back to a public STUN server by default.
- Which host gave hangup 4590, and whether ngrok's edge location matters to Plivo.

## Done-check
- [ ] Laptop on: a phone on mobile data, signed out, completes a 1-minute Gujarati browser call from the Vercel `/try` page.
- [ ] Laptop off: `/try` shows "bot offline" within 4 s.
- [ ] Two different networks get separate rate-limit counts (change 4).
- [ ] `docs/BUDGET.md` still shows ₹0 for hosting.

## Sources
- Hugging Face Spaces: https://huggingface.co/docs/hub/en/spaces-overview
- Oracle Always Free: https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm
- Koyeb scale to zero: https://www.koyeb.com/docs/run-and-scale/scale-to-zero
- Render free: https://render.com/docs/free
- Free tiers compared: https://flaviocopes.com/hosting-free-tiers/
- Cloudflare Realtime pricing: https://developers.cloudflare.com/realtime/pricing/
- Cloudflare TURN FAQ: https://developers.cloudflare.com/realtime/turn/faq/
- Cloudflare quick tunnels: https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/
- ngrok free plan limits: https://ngrok.com/docs/pricing-limits/free-plan-limits
- ngrok browser warning: https://ngrok.com/docs/faq/browser-warning
- Tailscale Funnel: https://tailscale.com/docs/features/tailscale-funnel
- Azure for Students: https://azure.microsoft.com/en-us/free/students/
