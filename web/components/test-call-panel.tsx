"use client";

import { useEffect, useRef } from "react";
import Link from "next/link";
import { ArrowUpRightIcon, MicIcon, MicOffIcon, PhoneOffIcon, RotateCwIcon, ServerOffIcon, TriangleAlertIcon, Volume2Icon } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Lang } from "@/lib/agent";
import type { CallError } from "@/lib/call-errors";
import { useT } from "@/lib/i18n";

export type TranscriptLine = { role: "agent" | "you"; text: string; lang: Lang };

export type TestCallProps = {
  state: "idle" | "connecting" | "live" | "ended" | "error";
  seconds: number;
  transcript: TranscriptLine[];
  booking?: { name: string; service: string; when: string };
  error?: CallError;
  needsTap?: boolean; // the browser refused to autoplay the agent's voice
  voiceLabel?: string;
  bot?: "checking" | "up" | "down"; // voice bot health; left out = assume up
  onRecheck?(): void;
  onStart(): void;
  onEnd(): void;
  onTapToHear?(): void;
};

const clock = (s: number) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

export function TestCallPanel({ state, seconds, transcript, booking, error, needsTap, voiceLabel, bot = "up", onRecheck, onStart, onEnd, onTapToHear }: TestCallProps) {
  const endRef = useRef<HTMLLIElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "nearest" });
  }, [transcript.length]);
  const { t } = useT();
  const mic = error === "mic";
  // the bot status only matters before a call; once one runs, its own state says what happens
  const gate = state === "idle" || state === "ended" || state === "error" ? bot : "up";

  return (
    <section aria-labelledby="test-call-title" className="flex h-full min-h-0 flex-col gap-3.5">
      <div>
        <h2 id="test-call-title" className="text-[22px] font-bold leading-tight">{t("navTest")}</h2>
        <p className="text-[13px] text-muted-foreground">{t("callSub")}</p>
      </div>

      <div
        role="status"
        className={`flex items-center gap-2.5 rounded-md px-3.5 py-3 ${gate === "down" ? "border bg-card" : state === "error" ? "border border-destructive bg-card text-destructive" : "bg-ink-panel text-[#f7f1e3]"}`}
      >
        {gate === "down" ? (
          <>
            <span aria-hidden className="size-2.5 rounded-full bg-muted-foreground/60" />
            <span className="font-semibold">{t("botOffline")}</span>
          </>
        ) : gate === "checking" ? (
          <>
            <span aria-hidden className="size-2.5 animate-spin rounded-full border-2 border-[#f7f1e3]/40 border-t-[#f7f1e3]" />
            <span className="font-semibold">{t("botChecking")}</span>
          </>
        ) : (
        <>
        {state === "live" && <span aria-hidden className="size-2.5 rounded-full bg-turmeric ring-4 ring-turmeric/30 motion-safe:animate-pulse" />}
        {state === "connecting" && <span aria-hidden className="size-2.5 animate-spin rounded-full border-2 border-[#f7f1e3]/40 border-t-[#f7f1e3]" />}
        {state === "error" && <TriangleAlertIcon aria-hidden className="size-4" />}
        <span className="font-semibold">
          {t(`st_${state}`, { voice: voiceLabel ?? t("agentVoice") })}
        </span>
        {(state === "live" || state === "ended") && (
          <span className="ml-auto font-heading text-[13px] font-semibold tracking-wider" aria-label={t("durationAria", { x: clock(seconds) })}>{clock(seconds)}</span>
        )}
        </>
        )}
      </div>

      {needsTap && state === "live" && (
        <Button variant="outline" className="w-fit" onClick={onTapToHear}><Volume2Icon /> {t("tapToHear")}</Button>
      )}

      <div className="min-h-48 flex-1 overflow-y-auto rounded-md border bg-card px-3.5">
        {gate === "down" ? (
          <div className="flex flex-col items-start gap-2 py-6">
            <ServerOffIcon className="size-5 text-muted-foreground" aria-hidden />
            <p className="font-semibold">{t("offTitle")}</p>
            <p className="text-sm text-muted-foreground">{t("offBody")}</p>
            <ul className="mt-2 grid gap-1.5 text-sm font-medium">
              <li>
                <Link href="/login" className="inline-flex min-h-11 items-center gap-1 rounded-sm underline underline-offset-4 outline-offset-2 focus-visible:outline-2 focus-visible:outline-ring">
                  {t("offBuilder")} <ArrowUpRightIcon aria-hidden className="size-3.5" />
                </Link>
              </li>
              <li>
                <a href="https://github.com/Addy4336/vaani-desk" target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-1 rounded-sm underline underline-offset-4 outline-offset-2 focus-visible:outline-2 focus-visible:outline-ring">
                  {t("offCode")} <ArrowUpRightIcon aria-hidden className="size-3.5" />
                </a>
              </li>
            </ul>
          </div>
        ) : state === "error" ? (
          <div className="flex flex-col items-start gap-2 py-6">
            {mic ? <MicOffIcon className="size-5 text-destructive" aria-hidden /> : <TriangleAlertIcon className="size-5 text-destructive" aria-hidden />}
            <p className="font-semibold">{mic ? t("micBlocked") : error && error !== "start" ? t(`ce_${error}_t`) : t("dropped")}</p>
            <p className="text-sm text-muted-foreground">
              {mic ? t("micHelp") : error && error !== "start" ? t(`ce_${error}`) : t("cantStart")}
            </p>
          </div>
        ) : transcript.length === 0 ? (
          <div className="flex flex-col items-start gap-2 py-6">
            <MicIcon className="size-5 text-primary" aria-hidden />
            <p className="font-semibold">{state === "connecting" ? t("askingMic") : t("nothingYet")}</p>
            <p className="text-sm text-muted-foreground">
              {t("emptyHelp")}
            </p>
          </div>
        ) : (
          <ol aria-live="polite" aria-label={t("transcript")}>
            {transcript.map((l, i) => (
              <li key={i} className="line-in border-b border-hairline-soft py-2.5 last:border-0">
                <div className="flex items-center justify-between gap-2">
                  <span className={`label-caps text-[11px] ${l.role === "agent" ? "text-primary" : "text-muted-foreground"}`}>{l.role === "agent" ? t("agent") : t("you")}</span>
                  <abbr title={t(l.lang)} className="rounded-sm border px-1.5 font-heading text-[11px] font-semibold uppercase no-underline">{l.lang}</abbr>
                </div>
                <p lang={l.lang} className="text-[15px] leading-relaxed">{l.text}</p>
              </li>
            ))}
            <li ref={endRef} aria-hidden />
          </ol>
        )}
      </div>

      {booking && (
        <div className="relative rounded-md border border-posted bg-card px-3.5 pb-3 pt-3 [border-bottom:4px_double_var(--primary)]" role="note" aria-label={t("bookingPosted")}>
          <p className="pr-24 font-semibold">{booking.name} · {booking.service}</p>
          <p className="text-[13px] text-muted-foreground">{booking.when} · {t("confirmedYes")}</p>
          <span className="stamp stamp-text absolute right-3 top-2.5 rounded-sm border-2 border-turmeric px-2 py-0.5 font-heading text-xs font-extrabold tracking-[0.12em] text-[#8a5a00] dark:text-turmeric">
            {t("posted")}
          </span>
        </div>
      )}

      {gate === "down" ? (
        <Button size="lg" variant="outline" className="h-12 w-full font-heading text-base font-bold" onClick={onRecheck}>
          <RotateCwIcon /> {t("offRecheck")}
        </Button>
      ) : gate === "checking" ? (
        <Button size="lg" className="h-12 w-full font-heading text-base font-bold" disabled>
          <MicIcon /> {state === "idle" ? t("talk") : t("talkAgain")}
        </Button>
      ) : state === "live" || state === "connecting" ? (
        <Button size="lg" className="h-12 w-full font-heading text-base font-bold" onClick={onEnd}>
          <PhoneOffIcon /> {t("endTest")}
        </Button>
      ) : (
        <Button size="lg" className="h-12 w-full font-heading text-base font-bold" onClick={onStart}>
          <MicIcon /> {state === "idle" ? t("talk") : t("talkAgain")}
        </Button>
      )}
    </section>
  );
}
