// ngrok may answer browser-like requests with an HTML warning page; this header makes it pass them through.
export const NGROK_SKIP = { "ngrok-skip-browser-warning": "1" };

const STUN: RTCIceServer[] = [{ urls: "stun:stun.cloudflare.com:3478" }];

// Short-lived TURN credentials from the bot. Any failure (bot down, 429, odd reply) falls back to public STUN,
// so the call still starts and the offer itself reports the real problem.
export async function fetchIceServers(): Promise<RTCIceServer[]> {
  try {
    const r = await fetch("/bot/api/ice", { headers: NGROK_SKIP, cache: "no-store", signal: AbortSignal.timeout(4000) });
    const j = (await r.json()) as { iceServers?: RTCIceServer[] };
    return r.ok && Array.isArray(j.iceServers) && j.iceServers.length ? j.iceServers : STUN;
  } catch {
    return STUN;
  }
}
