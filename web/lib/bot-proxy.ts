// The /bot passthrough to the voice bot (proxy.ts). BOT_URL and BOT_PROXY_SECRET are server-only, read per request.

// Unset outside dev means no target: /bot/* is a fast 404 the UI shows as "bot offline". Never falls back to localhost in prod.
export function botUrl(env: Record<string, string | undefined> = process.env): string {
  return env.BOT_URL || (env.NODE_ENV === "development" ? "http://localhost:8000" : "");
}

// The bot trusts x-vaani-client-ip only with the matching secret, so its rate limits key on the real visitor.
// On Vercel the first x-forwarded-for entry is the visitor: Vercel overwrites that header, so a visitor cannot forge it.
export function botHeaders(incoming: Headers, secret: string | undefined): Headers {
  const headers = new Headers(incoming);
  headers.delete("x-vaani-proxy-secret"); // never pass a visitor's own copies through
  headers.delete("x-vaani-client-ip");
  const ip = incoming.get("x-forwarded-for")?.split(",")[0].trim() || incoming.get("x-real-ip");
  if (secret && ip) {
    headers.set("x-vaani-proxy-secret", secret);
    headers.set("x-vaani-client-ip", ip);
  }
  return headers;
}
