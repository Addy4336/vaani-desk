import type { NextConfig } from "next";

const supabase = process.env.NEXT_PUBLIC_SUPABASE_URL ?? "";
// shortcut: 'unsafe-inline' scripts because Next's inline bootstrap scripts carry no nonce here (a nonce forces
// every page dynamic, which fights cacheComponents); move to a nonce from proxy.ts if inline script injection becomes a concern.
// The Pipecat WebRTC transport depends on daily-js, which downloads its helper bundle from Daily's CDN when a call starts
// and evals it. Without these hosts and 'unsafe-eval' the bundle is blocked, connect() never sends the offer, and every call
// ends in "audio could not connect".
// shortcut: this trusts Daily's CDN and allows eval on every page; the way out is passing the transport our own small
// mediaManager (getUserMedia only) so daily-js is never loaded, then dropping these hosts and 'unsafe-eval'.
const daily = "https://c.daily.co https://c.dailywebrtc.net";
const turnstile = "https://challenges.cloudflare.com"; // bot check before a call: its script plus the iframe it renders
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline' 'unsafe-eval' blob: ${daily} ${turnstile}`,
  `frame-src ${turnstile}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self'",
  `connect-src 'self' ${daily} ${supabase} ${supabase.replace(/^http/, "ws")}`, // Daily bundle fetch; Supabase REST/auth and realtime
  "media-src 'self' blob:", // the bot's WebRTC audio track
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Permissions-Policy", value: "microphone=(self), camera=(), geolocation=()" },
];

const nextConfig: NextConfig = {
  cacheComponents: true,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
