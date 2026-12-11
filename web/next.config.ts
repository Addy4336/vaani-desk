import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  cacheComponents: true,
  // The browser test call goes through this app to the voice bot, so the bot needs no CORS and its address stays server-side.
  async rewrites() {
    return [{ source: "/bot/:path*", destination: `${process.env.BOT_URL ?? "http://localhost:8000"}/:path*` }];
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
