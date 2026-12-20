import { describe, expect, it } from "vitest";
import { botHeaders, botUrl } from "./bot-proxy";

describe("botHeaders", () => {
  it("adds the secret and the first forwarded address", () => {
    const h = botHeaders(new Headers({ "x-forwarded-for": "1.2.3.4, 10.0.0.1", "content-type": "application/json" }), "s");
    expect(h.get("x-vaani-proxy-secret")).toBe("s");
    expect(h.get("x-vaani-client-ip")).toBe("1.2.3.4");
    expect(h.get("content-type")).toBe("application/json");
  });
  it("falls back to x-real-ip", () => {
    expect(botHeaders(new Headers({ "x-real-ip": "5.6.7.8" }), "s").get("x-vaani-client-ip")).toBe("5.6.7.8");
  });
  it("drops a visitor's own copies, and sends none without a secret", () => {
    const forged = { "x-forwarded-for": "1.2.3.4", "x-vaani-proxy-secret": "guess", "x-vaani-client-ip": "9.9.9.9" };
    expect(botHeaders(new Headers(forged), "s").get("x-vaani-client-ip")).toBe("1.2.3.4");
    const none = botHeaders(new Headers(forged), undefined);
    expect(none.has("x-vaani-proxy-secret") || none.has("x-vaani-client-ip")).toBe(false);
  });
  it("never forwards the Turnstile token to the bot", () => {
    expect(botHeaders(new Headers({ "x-turnstile-token": "tok" }), "s").has("x-turnstile-token")).toBe(false);
  });
});

describe("botUrl", () => {
  it("uses BOT_URL, falls back to localhost only in dev", () => {
    expect(botUrl({ BOT_URL: "https://b.example", NODE_ENV: "production" })).toBe("https://b.example");
    expect(botUrl({ NODE_ENV: "development" })).toBe("http://localhost:8000");
    expect(botUrl({ NODE_ENV: "production" })).toBe("");
  });
});
