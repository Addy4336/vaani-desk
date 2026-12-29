"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { PipecatClient } from "@pipecat-ai/client-js";
import { SmallWebRTCTransport } from "@pipecat-ai/small-webrtc-transport";
import type { Lang } from "./agent";
import type { TestCallProps } from "@/components/test-call-panel";
import { offerError } from "./call-errors";
import { fetchIceServers, NGROK_SKIP } from "./ice";
import { TOKEN_HEADER } from "./turnstile";
import { turnstileToken } from "./turnstile-client";

type Call = Pick<TestCallProps, "state" | "seconds" | "transcript" | "booking" | "error" | "needsTap">;
export const idleCall: Call = { state: "idle", seconds: 0, transcript: [] };

// Is the voice bot up? It often is not (no paid host yet), so the demo checks before offering the call button.
export function useBotStatus() {
  const [bot, setBot] = useState<"checking" | "up" | "down">("checking");
  const [phone, setPhone] = useState<string>();
  const probe = useCallback(() => {
    fetch("/api/bot-status", { cache: "no-store", signal: AbortSignal.timeout(4000) })
      .then((r) => r.json() as Promise<{ up: boolean; phone?: string }>)
      .then((j) => { setBot(j.up ? "up" : "down"); setPhone(j.phone); }, () => { setBot("down"); setPhone(undefined); });
  }, []);
  useEffect(probe, [probe]);
  return { bot, phone, recheck: () => { setBot("checking"); probe(); } };
}

// The chip shows the script the line is written in; the bot replies in the caller's language and script.
export function langOf(text: string): Lang {
  if (/[઀-૿]/.test(text)) return "gu";
  if (/[ऀ-ॿ]/.test(text)) return "hi";
  return "en";
}

// One browser test call to the voice bot. lang overrides the agent's own language for this call. The Next server proxies /bot/* to the bot (see next.config.ts).
export function useTestCall(slug: string, lang?: Lang) {
  const [call, setCall] = useState<Call>(idleCall);
  const client = useRef<PipecatClient | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    if (call.state !== "live") return;
    const t = setInterval(() => setCall((c) => ({ ...c, seconds: c.seconds + 1 })), 1000);
    return () => clearInterval(t);
  }, [call.state]);

  // bumped by hang-up and unmount, so a start() still waiting on the mic or the ICE fetch gives up instead of connecting
  const attempt = useRef(0);
  useEffect(() => () => { attempt.current++; void client.current?.disconnect(); audio.current?.remove(); }, []);

  const add = (role: "agent" | "you", text: string) => {
    const clean = text.trim();
    if (clean) setCall((c) => ({ ...c, transcript: [...c.transcript, { role, text: clean, lang: langOf(clean) }] }));
  };

  async function start() {
    const mine = ++attempt.current;
    setCall({ ...idleCall, state: "connecting" });
    // Ask for the mic first: if it is blocked, connecting would still show "On call" while nobody hears the caller.
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: true });
      s.getTracks().forEach((t) => t.stop());
    } catch (e) {
      const name = e instanceof DOMException ? e.name : "";
      setCall((c) => ({ ...c, state: "error", error: name === "NotAllowedError" || name === "NotFoundError" ? "mic" : "start" }));
      return;
    }
    // the bot check (when on) runs beside the ICE fetch; null means it failed or timed out
    const [token, iceServers] = await Promise.all([turnstileToken().catch(() => null), fetchIceServers()]);
    if (attempt.current !== mine) return;
    if (token === null) {
      setCall((c) => ({ ...c, state: "error", error: "captcha" }));
      return;
    }
    const pc = new PipecatClient({
      transport: new SmallWebRTCTransport({ iceServers }),
      enableMic: true,
      enableCam: false,
      callbacks: {
        onBotReady: () => setCall((c) => ({ ...c, state: "live" })),
        onUserTranscript: (d) => d.final && add("you", d.text),
        // each spoken sentence arrives once as "new" (and again as it is spoken); keep the first
        onBotOutput: (d) => d.aggregated_by === "sentence" && (d.spoken_status ?? "new") === "new" && add("agent", d.text),
        onServerMessage: (m) => m?.type === "booking" && setCall((c) => ({ ...c, booking: m.booking })),
        onTrackStarted: (track, p) => {
          if (track.kind !== "audio" || p?.local) return;
          // an <audio autoplay> in the page (the editor shows the panel twice, so it lives on body, not in the panel)
          const el = (audio.current ??= Object.assign(document.body.appendChild(document.createElement("audio")), { autoplay: true, hidden: true }));
          el.srcObject = new MediaStream([track]);
          el.play().catch(() => setCall((c) => ({ ...c, needsTap: true })));
        },
        onDisconnected: () => setCall((c) => (c.state === "error" ? c : { ...c, state: "ended" })),
      },
    });
    client.current = pc;
    // still not on the call after 15 s (offer stuck, or audio never connected, e.g. ICE blocked): say so and hang up
    const timer = setTimeout(() => {
      if (client.current !== pc || ["ready", "disconnecting", "disconnected", "error"].includes(pc.state)) return;
      setCall((c) => ({ ...c, state: "error", error: "network" }));
      void pc.disconnect().catch(() => {});
    }, 15000);
    try {
      await pc.connect({ webrtcRequestParams: { endpoint: "/bot/api/offer", headers: new Headers({ ...NGROK_SKIP, ...(token && { [TOKEN_HEADER]: token }) }), requestData: { tenant_id: slug, ...(lang && { lang }) } } });
    } catch (e) {
      clearTimeout(timer);
      const msg = e instanceof Error ? e.message : String(e);
      // a refused offer rejects with the fetch Response itself, or a TransportStartError carrying it as cause
      const res = [e, (e as { cause?: unknown })?.cause].find((x): x is Response => x instanceof Response);
      const detail = res ? await res.json().then((b) => String(b?.reason ?? b?.detail ?? ""), () => "") : "";
      setCall((c) => ({ ...c, state: "error", error: /permission|notallowed|denied/i.test(msg) ? "mic" : offerError(res?.status, detail) }));
      await pc.disconnect().catch(() => {});
    }
  }

  const tapToHear = () => audio.current?.play().then(() => setCall((c) => ({ ...c, needsTap: false })), () => {});

  async function end() {
    attempt.current++;
    await client.current?.disconnect();
    setCall((c) => ({ ...c, state: "ended" }));
  }

  return { call, setCall, start, end, tapToHear };
}
