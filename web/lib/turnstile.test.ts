import { afterEach, describe, expect, it, vi } from "vitest";
import { needsCaptcha, verifyTurnstile } from "./turnstile";

afterEach(() => vi.unstubAllGlobals());

const reply = (body: unknown) => vi.fn(async () => new Response(JSON.stringify(body)));

describe("verifyTurnstile", () => {
  it("skips the check when no secret is set", async () => {
    const fetch = reply({ success: false });
    vi.stubGlobal("fetch", fetch);
    expect(await verifyTurnstile(null, undefined, undefined)).toBe(true);
    expect(fetch).not.toHaveBeenCalled();
  });
  it("fails a missing token without asking Cloudflare", async () => {
    const fetch = reply({ success: true });
    vi.stubGlobal("fetch", fetch);
    expect(await verifyTurnstile(null, "1.2.3.4", "s")).toBe(false);
    expect(fetch).not.toHaveBeenCalled();
  });
  it("passes when siteverify says success, sending secret, token and visitor ip", async () => {
    const fetch = reply({ success: true });
    vi.stubGlobal("fetch", fetch);
    expect(await verifyTurnstile("tok", "1.2.3.4", "s")).toBe(true);
    const [url, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("https://challenges.cloudflare.com/turnstile/v0/siteverify");
    expect(Object.fromEntries(init.body as URLSearchParams)).toEqual({ secret: "s", response: "tok", remoteip: "1.2.3.4" });
  });
  it("fails on a refusal, an odd reply or a network error", async () => {
    vi.stubGlobal("fetch", reply({ success: false, "error-codes": ["invalid-input-response"] }));
    expect(await verifyTurnstile("tok", undefined, "s")).toBe(false);
    vi.stubGlobal("fetch", reply({ success: "yes" }));
    expect(await verifyTurnstile("tok", undefined, "s")).toBe(false);
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("timeout"); }));
    expect(await verifyTurnstile("tok", undefined, "s")).toBe(false);
  });
});

describe("needsCaptcha", () => {
  it("checks only the POSTed offer, both paths", () => {
    expect(needsCaptcha("POST", "/bot/api/offer")).toBe(true);
    expect(needsCaptcha("POST", "/bot/sessions/abc/api/offer")).toBe(true);
  });
  it("leaves the ICE-candidate PATCH, the ICE servers GET and other routes alone", () => {
    expect(needsCaptcha("PATCH", "/bot/api/offer")).toBe(false);
    expect(needsCaptcha("PATCH", "/bot/sessions/abc/api/offer")).toBe(false);
    expect(needsCaptcha("GET", "/bot/api/ice")).toBe(false);
    expect(needsCaptcha("POST", "/bot/api/say")).toBe(false);
  });
  it("is not fooled by encoding, case or a trailing slash", () => {
    expect(needsCaptcha("POST", "/bot/api/%6Fffer")).toBe(true);
    expect(needsCaptcha("POST", "/bot/API/Offer/")).toBe(true);
    expect(needsCaptcha("post", "/bot/api/offer")).toBe(true);
  });
});
