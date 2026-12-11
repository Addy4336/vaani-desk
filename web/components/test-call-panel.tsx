"use client";

import { useEffect, useRef } from "react";
import { MicIcon, MicOffIcon, PhoneOffIcon, TriangleAlertIcon, Volume2Icon } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Lang } from "@/lib/agent";

export type TranscriptLine = { role: "agent" | "you"; text: string; lang: Lang };

export type TestCallProps = {
  state: "idle" | "connecting" | "live" | "ended" | "error";
  seconds: number;
  transcript: TranscriptLine[];
  booking?: { name: string; service: string; when: string };
  error?: string;
  needsTap?: boolean; // the browser refused to autoplay the agent's voice
  voiceLabel?: string;
  onStart(): void;
  onEnd(): void;
  onTapToHear?(): void;
};

const clock = (s: number) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
const langLabel: Record<Lang, string> = { gu: "Gujarati", hi: "Hindi", en: "English" };

export function TestCallPanel({ state, seconds, transcript, booking, error, needsTap, voiceLabel = "agent voice", onStart, onEnd, onTapToHear }: TestCallProps) {
  const endRef = useRef<HTMLLIElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "nearest" });
  }, [transcript.length]);
  const mic = error?.toLowerCase().includes("microphone");

  return (
    <section aria-labelledby="test-call-title" className="flex h-full min-h-0 flex-col gap-3.5">
      <div>
        <h2 id="test-call-title" className="text-[22px] font-bold leading-tight">Talk to your agent</h2>
        <p className="text-[13px] text-muted-foreground">Browser call · free · switch language any time</p>
      </div>

      <div
        role="status"
        className={`flex items-center gap-2.5 rounded-md px-3.5 py-3 ${state === "error" ? "border border-destructive bg-card text-destructive" : "bg-ink-panel text-[#f7f1e3]"}`}
      >
        {state === "live" && <span aria-hidden className="size-2.5 rounded-full bg-turmeric ring-4 ring-turmeric/30 motion-safe:animate-pulse" />}
        {state === "connecting" && <span aria-hidden className="size-2.5 animate-spin rounded-full border-2 border-[#f7f1e3]/40 border-t-[#f7f1e3]" />}
        {state === "error" && <TriangleAlertIcon aria-hidden className="size-4" />}
        <span className="font-semibold">
          {{ idle: "Ready · not connected", connecting: "Connecting…", live: `On call · ${voiceLabel}`, ended: "Call ended", error: "Call could not start" }[state]}
        </span>
        {(state === "live" || state === "ended") && (
          <span className="ml-auto font-heading text-[13px] font-semibold tracking-wider" aria-label={`Duration ${clock(seconds)}`}>{clock(seconds)}</span>
        )}
      </div>

      {needsTap && state === "live" && (
        <Button variant="outline" className="w-fit" onClick={onTapToHear}><Volume2Icon /> Tap to hear the agent</Button>
      )}

      <div className="min-h-48 flex-1 overflow-y-auto rounded-md border bg-card px-3.5">
        {state === "error" ? (
          <div className="flex flex-col items-start gap-2 py-6">
            {mic ? <MicOffIcon className="size-5 text-destructive" aria-hidden /> : <TriangleAlertIcon className="size-5 text-destructive" aria-hidden />}
            <p className="font-semibold">{mic ? "Microphone is blocked" : "The call dropped"}</p>
            <p className="text-sm text-muted-foreground">
              {mic
                ? "Allow microphone access from the lock icon in the address bar, then press Talk to your agent again."
                : error || "Check your connection and try again. Your agent settings are saved."}
            </p>
          </div>
        ) : transcript.length === 0 ? (
          <div className="flex flex-col items-start gap-2 py-6">
            <MicIcon className="size-5 text-primary" aria-hidden />
            <p className="font-semibold">{state === "connecting" ? "Asking for your microphone…" : "Nothing said yet"}</p>
            <p className="text-sm text-muted-foreground">
              Press the button, allow the microphone, and speak in Gujarati, Hindi or English. Try switching language mid-sentence; ask to book a slot and say yes when it reads it back.
            </p>
          </div>
        ) : (
          <ol aria-live="polite" aria-label="Transcript">
            {transcript.map((l, i) => (
              <li key={i} className="line-in border-b border-hairline-soft py-2.5 last:border-0">
                <div className="flex items-center justify-between gap-2">
                  <span className={`label-caps text-[11px] ${l.role === "agent" ? "text-primary" : "text-muted-foreground"}`}>{l.role === "agent" ? "Agent" : "You"}</span>
                  <abbr title={langLabel[l.lang]} className="rounded-sm border px-1.5 font-heading text-[11px] font-semibold uppercase no-underline">{l.lang}</abbr>
                </div>
                <p lang={l.lang} className="text-[15px] leading-relaxed">{l.text}</p>
              </li>
            ))}
            <li ref={endRef} aria-hidden />
          </ol>
        )}
      </div>

      {booking && (
        <div className="relative rounded-md border border-posted bg-card px-3.5 pb-3 pt-3 [border-bottom:4px_double_var(--primary)]" role="note" aria-label="Booking posted">
          <p className="pr-24 font-semibold">{booking.name} · {booking.service}</p>
          <p className="text-[13px] text-muted-foreground">{booking.when} · confirmed after a spoken &ldquo;yes&rdquo;</p>
          <span className="stamp absolute right-3 top-2.5 rounded-sm border-2 border-turmeric px-2 py-0.5 font-heading text-xs font-extrabold tracking-[0.12em] text-[#8a5a00] dark:text-turmeric">
            POSTED
          </span>
        </div>
      )}

      {state === "live" || state === "connecting" ? (
        <Button size="lg" className="h-12 w-full font-heading text-base font-bold" onClick={onEnd}>
          <PhoneOffIcon /> End test call
        </Button>
      ) : (
        <Button size="lg" className="h-12 w-full font-heading text-base font-bold" onClick={onStart}>
          <MicIcon /> {state === "idle" ? "Talk to your agent" : "Talk again"}
        </Button>
      )}
    </section>
  );
}
