import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchIceServers, NGROK_SKIP } from "./ice";

const turn = [{ urls: ["turn:t.example:3478"], username: "u", credential: "c" }];
const answer = (status: number, body: unknown) => vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }));
afterEach(() => vi.unstubAllGlobals());

describe("fetchIceServers", () => {
  it("returns the bot's servers and sends the ngrok header", async () => {
    const f = answer(200, { iceServers: turn });
    vi.stubGlobal("fetch", f);
    expect(await fetchIceServers()).toEqual(turn);
    expect(f.mock.calls[0][0]).toBe("/bot/api/ice");
    expect(f.mock.calls[0][1].headers).toEqual(NGROK_SKIP);
  });
  it.each([
    ["a 429", answer(429, { error: "rate_limited", reason: "rate" })],
    ["a 502", answer(502, {})],
    ["an empty list", answer(200, { iceServers: [] })],
    ["a network error", vi.fn().mockRejectedValue(new TypeError("fail"))],
  ])("falls back to public STUN on %s", async (_, f) => {
    vi.stubGlobal("fetch", f);
    expect(await fetchIceServers()).toEqual([{ urls: "stun:stun.cloudflare.com:3478" }]);
  });
});
