"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/app-shell";
import { Notice, testCallHref } from "@/components/notice";
import { listAgents } from "@/lib/agents-store";
import { dateLabel, dayLabel, istDay, listBookings, type Booking } from "@/lib/calls";
import type { AgentConfig } from "@/lib/agent";
import { useT } from "@/lib/i18n";

export default function BookingsPage() {
  return <Suspense><Bookings /></Suspense>;
}

// [day, bookings] groups: upcoming days soonest first, then past days latest first. Rows arrive sorted by day, slot.
function group(rows: Booking[], today: string) {
  const days = new Map<string, Booking[]>();
  for (const b of rows) days.set(b.day, [...(days.get(b.day) ?? []), b]);
  const all = [...days];
  return { upcoming: all.filter(([d]) => d >= today), past: all.filter(([d]) => d < today).reverse() };
}

function Bookings() {
  const agentSlug = useSearchParams().get("agent");
  const [rows, setRows] = useState<Booking[] | null | "error">(null);
  const [agents, setAgents] = useState<AgentConfig[]>([]);
  const { t, lang: ui } = useT();
  useEffect(() => {
    listBookings(agentSlug).then(setRows, () => setRows("error"));
    listAgents().then(setAgents, () => {});
  }, [agentSlug]);

  const name = (slug: string) => agents.find((a) => a.id === slug)?.name || slug;
  const today = istDay(new Date());
  const { upcoming, past } = Array.isArray(rows) ? group(rows, today) : { upcoming: [], past: [] };

  const section = (title: string, days: [string, Booking[]][], posted: boolean) =>
    days.length > 0 && (
      <section aria-label={title} className="mb-8">
        <h2 className="label-caps mb-2 text-primary">{title}</h2>
        {days.map(([day, list]) => (
          <div key={day} className="mb-4 rounded-md border bg-card">
            <h3 className="border-b px-4 py-2 font-heading text-base font-bold [font-stretch:85%]" suppressHydrationWarning>
              {dayLabel(day, today, ui, [t("today"), t("tomorrow"), t("yesterday")])}
              {dayLabel(day, today, ui, [t("today"), t("tomorrow"), t("yesterday")]) !== dateLabel(day, ui) && <span className="ml-2 font-normal text-muted-foreground">{dateLabel(day, ui)}</span>}
            </h3>
            <ul>
              {list.map((b) => (
                <li key={b.id} className="relative flex flex-wrap items-baseline gap-x-4 gap-y-1 border-b border-hairline-soft px-4 py-3 last:border-0">
                  <span className="w-14 font-heading text-lg font-bold tabular-nums">{b.slot}</span>
                  <span className="grid min-w-0 flex-1 gap-0.5 pr-20">
                    <span className="font-semibold">{b.name} · {b.service}</span>
                    <span className="text-[13px] text-muted-foreground">
                      {name(b.agent_slug)}
                      {b.call_id && <> · <Link href={`/calls?call=${encodeURIComponent(b.call_id)}`} className="underline underline-offset-2 hover:text-foreground">{t("callTranscript")}</Link></>}
                    </span>
                  </span>
                  {b.test ? (
                    <span className="absolute right-4 top-3 rounded-sm border border-dashed px-1.5 py-0.5 font-heading text-[11px] font-semibold uppercase text-muted-foreground">
                      {t("testBooking")}
                    </span>
                  ) : posted && (
                    <span aria-label={t("confirmed")} className="stamp-text absolute right-4 top-3 rotate-[-6deg] rounded-sm border-2 border-turmeric px-1.5 py-0.5 font-heading text-[11px] font-extrabold tracking-[0.12em] text-[#8a5a00] dark:text-turmeric">
                      {t("posted")}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </section>
    );

  return (
    <>
      <PageHeader title={t("navBookings")} />
      <div className="max-w-3xl px-4 py-6 md:px-10">
        {agentSlug && (
          <p className="mb-3 text-sm text-muted-foreground">
            {t("bookingsFor").split("{name}")[0]}<span className="font-semibold text-foreground">{name(agentSlug)}</span>{t("bookingsFor").split("{name}")[1]} ·{" "}
            <Link href="/bookings" className="underline underline-offset-2 hover:text-foreground">{t("showAll")}</Link>
          </p>
        )}
        {rows === null ? (
          <div aria-busy="true" aria-label={t("loadingBookings")} className="rounded-md border bg-card">
            {[0, 1, 2].map((k) => <div key={k} className="border-b border-hairline-soft px-4 py-4 last:border-0"><Skeleton className="h-4 w-2/3 bg-muted" /></div>)}
          </div>
        ) : rows === "error" ? (
          <div className="rounded-md border bg-card"><Notice alert title={t("bookingsErr")} body={t("checkNet")} /></div>
        ) : rows.length === 0 ? (
          <div className="rounded-md border bg-card">
            <Notice title={t("noBookings")} body={t("noBookingsBody")}>
              <Button asChild className="mt-4"><Link href={testCallHref(agents, agentSlug)}>{t("makeTest")}</Link></Button>
            </Notice>
          </div>
        ) : (
          <>
            {upcoming.length === 0 && <p className="mb-6 text-sm text-muted-foreground">{t("noUpcoming")}</p>}
            {section(t("upcoming"), upcoming, true)}
            {section(t("past"), past, false)}
          </>
        )}
      </div>
    </>
  );
}
