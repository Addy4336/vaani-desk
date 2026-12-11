"use client";

import { useEffect, useRef, useState } from "react";
import { PipecatClient } from "@pipecat-ai/client-js";
import { SmallWebRTCTransport } from "@pipecat-ai/small-webrtc-transport";
import type { Lang } from "./agent";
import type { TestCallProps } from "@/components/test-call-panel";

type Call = Pick<TestCallProps, "state" | "seconds" | "transcript" | "booking" | "error">;
export const idleCall: Call = { state: "idle", seconds: 0, transcript: [] };

// The chip shows the script the line is written in; the bot replies in the caller's language and script.
export function langOf(text: string): Lang {
  if (/[઀-૿]/.test(text)) return "gu";
  if (/[ऀ-ॿ]/.test(text)) return "hi";
  return "en";
}

// One browser test call to the voice bot. The Next server proxies /bot/* to the bot (see next.config.ts).
export function useTestCall(slug: string) {
  const [call, setCall] = useState<Call>(idleCall);
  const client = useRef<PipecatClient | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    if (call.state !== "live") return;
    const t = setInterval(() => setCall((c) => ({ ...c, seconds: c.seconds + 1 })), 1000);
    return () => clearInterval(t);
  }, [call.state]);

  useEffect(() => () => void client.current?.disconnect(), []);

  const add = (role: "agent" | "you", text: string) => {
    const clean = text.trim();
    if (clean) setCall((c) => ({ ...c, transcript: [...c.transcript, { role, text: clean, lang: langOf(clean) }] }));
  };

  async function start() {
    setCall({ ...idleCall, state: "connecting" });
    const pc = new PipecatClient({
      transport: new SmallWebRTCTransport(),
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
          audio.current ??= new Audio();
          audio.current.srcObject = new MediaStream([track]);
          void audio.current.play();
        },
        onDisconnected: () => setCall((c) => (c.state === "error" ? c : { ...c, state: "ended" })),
      },
    });
    client.current = pc;
    try {
      await pc.connect({ webrtcRequestParams: { endpoint: "/bot/api/offer", requestData: { tenant_id: slug } } });
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      const denied = /permission|notallowed|denied/i.test(msg);
      setCall((c) => ({
        ...c,
        state: "error",
        error: denied
          ? "Your browser blocked the microphone. Allow it in the address bar, then try again."
          : "We couldn't start the call. Check your internet and microphone, then try again.",
      }));
      await pc.disconnect().catch(() => {});
    }
  }

  async function end() {
    await client.current?.disconnect();
    setCall((c) => ({ ...c, state: "ended" }));
  }

  return { call, setCall, start, end };
}
