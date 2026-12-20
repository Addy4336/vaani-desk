// Why a browser test call failed; the panel shows each as a short message in the interface language.
export type CallError = "mic" | "start" | "rate" | "daily" | "busy" | "offline" | "network" | "captcha";

// Maps an /api/offer refusal (app/webrtc.py) to a message. status undefined: the request never got an answer.
// 429 covers three limits: per-hour offers, the daily spend guard, all lines busy. Callers pass the reply's `reason`
// ("rate" | "daily" | "busy"), falling back to its detail text for an older bot.
export function offerError(status: number | undefined, detail = ""): CallError {
  if (status === undefined) return "network";
  if (status === 403 && detail === "captcha") return "captcha"; // the web proxy's Turnstile check (proxy.ts)
  if (status === 429) return /busy/i.test(detail) ? "busy" : /daily/i.test(detail) ? "daily" : "rate";
  if (status >= 500) return "offline"; // 503 = bot not configured; 500/502/504 = the proxy could not reach it
  return "start";
}
