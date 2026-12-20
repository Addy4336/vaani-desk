import { describe, expect, it } from "vitest";
import { offerError } from "./call-errors";

describe("offerError", () => {
  it("tells the three 429s apart by the bot's detail text", () => {
    expect(offerError(429, "too many test calls from this address, try again in an hour")).toBe("rate");
    expect(offerError(429, "daily call limit reached (cap), try again tomorrow")).toBe("daily");
    expect(offerError(429, "all test lines are busy, try again in a few minutes")).toBe("busy");
    expect(offerError(429)).toBe("rate");
  });
  it("treats server errors as the bot being offline", () => {
    expect(offerError(503, "missing in .env: X")).toBe("offline");
    expect(offerError(500)).toBe("offline");
  });
  it("a 403 from the proxy's bot check is its own error; other 403s are a failed start", () => {
    expect(offerError(403, "captcha")).toBe("captcha");
    expect(offerError(403, "forbidden")).toBe("start");
  });
  it("no answer is a network problem; other refusals are a plain failed start", () => {
    expect(offerError(undefined)).toBe("network");
    expect(offerError(404, "unknown tenant")).toBe("start");
  });
});
