// Cloudflare Turnstile in front of starting a browser call, so scripts cannot burn the free-tier quota.
// proxy.ts checks it; the secret (TURNSTILE_SECRET_KEY) is server-only and passed in, so this file never reads it.

export const TOKEN_HEADER = "x-turnstile-token";

// Only the SDP offer starts a call and spends quota. The PATCH that trickles ICE candidates and GET /api/ice stay unchecked.
// Decoded and case-insensitive so an encoded path (/api/%6Fffer) cannot slip past to the bot, which decodes it.
// shortcut: a mid-call renegotiation re-POSTs the offer with the first, already used token and gets 403, so a call that
// needs a reconnect ends; upgrade by skipping the check for a pc_id the bot vouches for if that shows up in practice.
export function needsCaptcha(method: string, path: string): boolean {
  let p = path;
  try {
    p = decodeURIComponent(path);
  } catch {} // malformed escapes: match the raw path
  return method.toUpperCase() === "POST" && /\/api\/offer\/?$/i.test(p);
}

// true when the visitor passed, or when no secret is set (check off). No token, a refusal, an error or a slow answer all fail.
export async function verifyTurnstile(token: string | null, ip: string | undefined, secret: string | undefined): Promise<boolean> {
  if (!secret) return true;
  if (!token) return false;
  const body = new URLSearchParams({ secret, response: token });
  if (ip) body.set("remoteip", ip);
  try {
    const r = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", { method: "POST", body, signal: AbortSignal.timeout(5000) });
    return ((await r.json()) as { success?: unknown }).success === true;
  } catch {
    return false;
  }
}
