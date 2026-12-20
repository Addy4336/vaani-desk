import { expect, test } from "vitest";
import nextConfig from "../next.config";

// The call needs daily-js's helper bundle (Daily's CDN, evaluated, plus an AudioWorklet from a blob: URL).
// Without these the offer is never sent and every call ends in "audio could not connect".
test("the CSP lets the WebRTC transport load daily-js's bundle", async () => {
  const headers = (await nextConfig.headers!())[0].headers;
  const csp = headers.find((h) => h.key === "Content-Security-Policy")!.value;
  const directive = (name: string) => csp.split("; ").find((d) => d.startsWith(`${name} `))!;
  for (const src of ["https://c.daily.co", "https://c.dailywebrtc.net", "'unsafe-eval'", "blob:"]) expect(directive("script-src")).toContain(src);
  for (const src of ["https://c.daily.co", "https://c.dailywebrtc.net"]) expect(directive("connect-src")).toContain(src);
});

// The Turnstile bot check loads its script from Cloudflare and renders in an iframe; blocked, no call can start.
test("the CSP lets the Turnstile widget load", async () => {
  const headers = (await nextConfig.headers!())[0].headers;
  const csp = headers.find((h) => h.key === "Content-Security-Policy")!.value;
  const directive = (name: string) => csp.split("; ").find((d) => d.startsWith(`${name} `))!;
  expect(directive("script-src")).toContain("https://challenges.cloudflare.com");
  expect(directive("frame-src")).toContain("https://challenges.cloudflare.com");
});
