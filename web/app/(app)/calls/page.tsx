"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { ChevronRightIcon, GlobeIcon, PhoneIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { PageHeader } from "@/components/app-shell";
import { Notice, testCallHref } from "@/components/notice";
import { listAgents } from "@/lib/agents-store";
import { duration, getCall, listCalls, relative, stamp, type Call } from "@/lib/calls";
import { useT, type Key } from "@/lib/i18n";
import { langOf } from "@/lib/use-test-call";
import type { AgentConfig, Lang } from "@/lib/agent";

export default function CallsPage() {
  return <Suspense><Calls /></Suspense>;
}

function LangChip({ lang, count }: { lang: Lang; count?: number }) {
  const { t } = useT();
  return (
    <span className="rounded-sm border px-1.5 font-heading text-[11px] font-semibold uppercase">
      <span aria-hidden>{lang}</span><span className="sr-only">{t(lang)}</span>{count != null && <span className="ml-1 font-normal text-muted-foreground">{count}</span>}
    </span>
  );
}

function Calls() {
  const params = useSearchParams();
  const router = useRouter();
  const path = usePathname();
  const agentSlug = params.get("agent");
  const openId = params.get("call");
  const [calls, setCalls] = useState<Call[] | null | "error">(null);
  const [agents, setAgents] = useState<AgentConfig[]>([]);
  const [extra, setExtra] = useState<Call | null | "error">(null); // a linked call older than the newest 50
  const [retry, setRetry] = useState(0);
  const { t, lang: ui } = useT();
  // outcomes the bot writes (booked / answered / timeout); anything else shows as written
  const outcome = (o: string) => (["booked", "answered", "timeout"].includes(o) ? t(`out_${o}` as Key) : o);
  const channel = (c: Call) => (c.channel === "phone" ? t("phone") : t("browserTest"));

  useEffect(() => {
    listCalls(agentSlug).then(setCalls, () => setCalls("error"));
    listAgents().then(setAgents, () => {});
  }, [agentSlug]);

  const list = Array.isArray(calls) ? calls : [];
  const open = list.find((c) => c.id === openId) ?? (extra !== "error" && extra?.id === openId ? extra : null);
  useEffect(() => {
    if (openId && Array.isArray(calls) && !calls.some((c) => c.id === openId)) getCall(openId).then((c) => setExtra(c ?? "error"), () => setExtra("error"));
  }, [openId, calls, retry]);

  const name = (slug: string) => agents.find((a) => a.id === slug)?.name || slug;
  const link = (id: string | null) => {
    const q = new URLSearchParams(params);
    if (id) q.set("call", id); else q.delete("call");
    return `${path}${q.size ? `?${q}` : ""}`;
  };

  return (
    <>
      <PageHeader title={t("navCalls")} />
      <div className="max-w-4xl px-4 py-6 md:px-10">
        {agentSlug && (
          <p className="mb-3 text-sm text-muted-foreground">
            {t("callsFor").split("{name}")[0]}<span className="font-semibold text-foreground">{name(agentSlug)}</span>{t("callsFor").split("{name}")[1]} ·{" "}
            <Link href="/calls" className="underline underline-offset-2 hover:text-foreground">{t("showAll")}</Link>
          </p>
        )}
        <div className="rounded-md border bg-card">
          {calls === null ? (
            <div aria-busy="true" aria-label={t("loadingCalls")}>
              {[0, 1, 2].map((k) => (
                <div key={k} className="grid gap-2 border-b border-hairline-soft px-4 py-4 last:border-0">
                  <Skeleton className="h-4 w-1/3 bg-muted" /><Skeleton className="h-3 w-1/2 bg-muted" />
                </div>
              ))}
            </div>
          ) : calls === "error" ? (
            <Notice alert title={t("callsErr")} body={t("checkNet")} />
          ) : calls.length === 0 ? (
            <Notice title={t("noCalls")} body={t("noCallsBody")}>
              <Button asChild className="mt-4"><Link href={testCallHref(agents, agentSlug)}>{t("makeTest")}</Link></Button>
            </Notice>
          ) : (
            <ul>
              {calls.map((c) => (
                <li key={c.id} className="border-b border-hairline-soft last:border-0">
                  <Link href={link(c.id)} scroll={false} className="flex items-center gap-3 px-4 py-3.5 outline-offset-[-2px] hover:bg-muted/60">
                    <span className="grid min-w-0 flex-1 gap-1">
                      <span className="flex flex-wrap items-baseline gap-x-3">
                        <span className="font-heading text-lg font-bold [font-stretch:85%]">{name(c.agent_slug)}</span>
                        <span className="text-sm text-muted-foreground" suppressHydrationWarning>{relative(c.started_at, ui)} · {stamp(c.started_at, ui)}</span>
                      </span>
                      <span className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-sm">
                        <span className="inline-flex items-center gap-1 text-muted-foreground">
                          {c.channel === "phone" ? <PhoneIcon aria-hidden className="size-3.5" /> : <GlobeIcon aria-hidden className="size-3.5" />}
                          {channel(c)}{c.channel === "phone" && c.caller_tail ? ` ··${c.caller_tail}` : ""}
                        </span>
                        <span className="font-heading tabular-nums" aria-label={t("durationAria", { x: duration(c.seconds) })}>{duration(c.seconds)}</span>
                        <span className="flex gap-1">{(Object.entries(c.languages ?? {}) as [Lang, number][]).map(([l, n]) => <LangChip key={l} lang={l} count={n} />)}</span>
                        {c.outcome && <span className="font-medium first-letter:uppercase">{outcome(c.outcome)}</span>}
                      </span>
                    </span>
                    <ChevronRightIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <Sheet open={!!openId} onOpenChange={(o) => !o && router.replace(link(null), { scroll: false })}>
        <SheetContent className="w-full gap-0 sm:max-w-lg">
          <SheetHeader className="border-b">
            <SheetTitle className="font-heading text-xl">{open ? name(open.agent_slug) : t("call")}</SheetTitle>
            <SheetDescription>
              {open ? `${stamp(open.started_at, ui)} · ${channel(open)} · ${duration(open.seconds)}${open.outcome ? ` · ${outcome(open.outcome)}` : ""}` : t("loadingCall")}
            </SheetDescription>
          </SheetHeader>
          <div className="flex-1 overflow-y-auto px-4">
            {!open && extra === "error" ? (
              <Notice alert title={t("callErr")} body={t("checkNet")}>
                <Button variant="outline" className="mt-4" onClick={() => { setExtra(null); setRetry(retry + 1); }}>{t("retry")}</Button>
              </Notice>
            ) : !open ? (
              <Skeleton className="mt-4 h-24 bg-muted" />
            ) : open.transcript.length === 0 ? (
              <Notice title={t("nothingSaid")} body={t("nothingSaidBody")} />
            ) : (
              <ol aria-label={t("transcript")}>
                {open.transcript.map((l, i) => {
                  const lang = l.lang ?? langOf(l.text);
                  return (
                    <li key={i} className="border-b border-hairline-soft py-2.5 last:border-0">
                      <div className="flex items-center justify-between gap-2">
                        <span className={`label-caps text-[11px] ${l.role === "agent" ? "text-primary" : "text-muted-foreground"}`}>{l.role === "agent" ? t("agent") : t("caller")}</span>
                        <LangChip lang={lang} />
                      </div>
                      <p lang={lang} className="text-[15px] leading-relaxed">{l.text}</p>
                    </li>
                  );
                })}
              </ol>
            )}
          </div>
        </SheetContent>
      </Sheet>
    </>
  );
}
