import type { NextConfig } from "next";

const supabase = process.env.NEXT_PUBLIC_SUPABASE_URL ?? "";
// shortcut: 'unsafe-inline' scripts because Next's inline bootstrap scripts carry no nonce here (a nonce forces
// every page dynamic, which fights cacheComponents); move to a nonce from proxy.ts if inline script injection becomes a concern.
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${process.env.NODE_ENV === "development" ? " 'unsafe-eval'" : ""}`, // dev: React uses eval for stack traces
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self'",
  `connect-src 'self' ${supabase} ${supabase.replace(/^http/, "ws")}`, // Supabase REST/auth and realtime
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
  // The browser test call goes through this app to the voice bot, so the bot needs no CORS and its address stays server-side.
  // Read at build time. Unset outside dev means no rewrite, so /bot/* is a fast 404 the UI shows as "bot offline".
  async rewrites() {
    const bot = process.env.BOT_URL || (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");
    return bot ? [{ source: "/bot/:path*", destination: `${bot}/:path*` }] : [];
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
