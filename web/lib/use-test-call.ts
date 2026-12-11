"use client";

import { useEffect, useRef, useState } from "react";
import { PipecatClient } from "@pipecat-ai/client-js";
import { SmallWebRTCTransport } from "@pipecat-ai/small-webrtc-transport";
import type { Lang } from "./agent";
import type { TestCallProps } from "@/components/test-call-panel";

type Call = Pick<TestCallProps, "state" | "seconds" | "transcript" | "booking" | "error" | "needsTap">;
export const idleCall: Call = { state: "idle", seconds: 0, transcript: [] };
const micBlocked = "Your browser blocked the microphone. Allow it in the address bar, then try again.";
const cantStart = "We couldn't start the call. Check your internet and microphone, then try again.";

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

  useEffect(() => () => { void client.current?.disconnect(); audio.current?.remove(); }, []);

  const add = (role: "agent" | "you", text: string) => {
    const clean = text.trim();
    if (clean) setCall((c) => ({ ...c, transcript: [...c.transcript, { role, text: clean, lang: langOf(clean) }] }));
  };

  async function start() {
    setCall({ ...idleCall, state: "connecting" });
    // Ask for the mic first: if it is blocked, connecting would still show "On call" while nobody hears the caller.
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: true });
      s.getTracks().forEach((t) => t.stop());
    } catch (e) {
      const name = e instanceof DOMException ? e.name : "";
      setCall((c) => ({ ...c, state: "error", error: name === "NotAllowedError" || name === "NotFoundError" ? micBlocked : cantStart }));
      return;
    }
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
          // an <audio autoplay> in the page (the editor shows the panel twice, so it lives on body, not in the panel)
          const el = (audio.current ??= Object.assign(document.body.appendChild(document.createElement("audio")), { autoplay: true, hidden: true }));
          el.srcObject = new MediaStream([track]);
          el.play().catch(() => setCall((c) => ({ ...c, needsTap: true })));
        },
        onDisconnected: () => setCall((c) => (c.state === "error" ? c : { ...c, state: "ended" })),
      },
    });
    client.current = pc;
    // still not on the call after 15 s (offer stuck, or the bot never got ready): say so and hang up
    const timer = setTimeout(() => {
      if (client.current !== pc || ["ready", "disconnecting", "disconnected", "error"].includes(pc.state)) return;
      setCall((c) => ({ ...c, state: "error", error: cantStart }));
      void pc.disconnect().catch(() => {});
    }, 15000);
    try {
      await pc.connect({ webrtcRequestParams: { endpoint: "/bot/api/offer", requestData: { tenant_id: slug } } });
    } catch (e) {
      clearTimeout(timer);
      const msg = e instanceof Error ? e.message : String(e);
      setCall((c) => ({ ...c, state: "error", error: /permission|notallowed|denied/i.test(msg) ? micBlocked : cantStart }));
      await pc.disconnect().catch(() => {});
    }
  }

  const tapToHear = () => audio.current?.play().then(() => setCall((c) => ({ ...c, needsTap: false })), () => {});

  async function end() {
    await client.current?.disconnect();
    setCall((c) => ({ ...c, state: "ended" }));
  }

  return { call, setCall, start, end, tapToHear };
}
