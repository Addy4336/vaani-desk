"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRightIcon, GlobeIcon, MicIcon, PhoneIcon, ServerIcon, DatabaseIcon } from "lucide-react";
import { LangSwitch } from "@/components/lang-switch";
import { SampleCall } from "@/components/landing/sample-call";
import { supabase } from "@/lib/supabase";
import { useT, type Key } from "@/lib/i18n";

const REPO = "https://github.com/Addy4336/vaani-desk";
const steps: [Key, Key][] = [["l_step1", "l_step1Body"], ["l_step2", "l_step2Body"], ["l_step3", "l_step3Body"]];
const eng: [Key, Key][] = [
  ["l_engSwitch", "l_engSwitchBody"], ["l_engGate", "l_engGateBody"], ["l_engDouble", "l_engDoubleBody"],
  ["l_engSpend", "l_engSpendBody"], ["l_engRt", "l_engRtBody"], ["l_engRls", "l_engRlsBody"],
];
const arch = [
  { icon: GlobeIcon, name: "l_archClient", tech: "WebRTC · Plivo" },
  { icon: ServerIcon, name: "l_archBot", tech: "Pipecat · Deepgram · Gemini · Gujarati TTS" },
  { icon: DatabaseIcon, name: "l_archDb", tech: "Supabase Postgres · RLS" },
] as const;

const onRail = "outline-offset-4 focus-visible:outline-rail-foreground";
const primaryCta = "inline-flex min-h-12 items-center justify-center gap-2 rounded-md px-5 text-[17px] font-semibold transition-colors";

export function Landing() {
  const { t } = useT();
  // Same session check the app uses (the Supabase browser client); signed-in visitors go straight to their agents.
  const [buildHref, setBuildHref] = useState("/login");
  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => data.user && setBuildHref("/agents"), () => {});
  }, []);

  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-10 focus:rounded-md focus:bg-card focus:px-3 focus:py-2 focus:text-foreground">{t("skipToContent")}</a>
      <header className="bg-rail text-rail-foreground">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 pt-5 sm:px-8">
          <Link href="/" className={`font-heading text-[26px] font-extrabold [font-stretch:80%] ${onRail}`}>VaaniDesk</Link>
          <div className="flex items-center gap-4">
            <LangSwitch />
            <a href={REPO} className={`hidden min-h-11 items-center text-sm font-medium underline underline-offset-4 sm:inline-flex ${onRail}`}>{t("l_github")}</a>
          </div>
        </div>
      </header>

      <main id="main" className="flex-1">
        <section className="border-b-[6px] border-turmeric bg-rail text-rail-foreground">
          <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 pb-14 pt-10 sm:px-8 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] lg:gap-16 lg:pb-24 lg:pt-16">
            <div>
              <h1 className="text-[34px] font-bold leading-[1.05] sm:text-[44px] lg:text-[56px]">{t("l_heroTitle")}</h1>
              <p className="mt-5 max-w-[60ch] text-[17px] leading-relaxed opacity-90">{t("l_heroSub")}</p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
                <Link href="/try" className={`${primaryCta} bg-[#fffdf7] text-[#9e1b2b] hover:bg-[#efe7d3] ${onRail}`}>
                  <MicIcon aria-hidden className="size-5" /> {t("l_ctaTry")}
                </Link>
                <Link href={buildHref} className={`${primaryCta} border border-rail-foreground/60 hover:bg-black/15 ${onRail}`}>
                  {t("l_ctaBuild")} <ArrowRightIcon aria-hidden className="size-5" />
                </Link>
              </div>
              <p className="mt-3 text-sm opacity-85">{t("l_ctaNote")}</p>
              <p className="mt-4 max-w-[60ch] border-l-2 border-turmeric pl-3 text-sm leading-relaxed opacity-90">{t("l_status")}</p>
            </div>
            <SampleCall />
          </div>
        </section>

        <section aria-labelledby="how" className="mx-auto max-w-6xl px-5 py-16 sm:px-8 lg:py-24">
          <h2 id="how" className="text-[28px] font-bold sm:text-[34px]">{t("l_howTitle")}</h2>
          <ol className="mt-8 border-t">
            {steps.map(([title, body], i) => (
              <li key={title} className="grid gap-1 border-b py-5 sm:grid-cols-[4rem_14rem_1fr] sm:gap-6">
                <span aria-hidden className="font-heading text-[28px] font-bold leading-none text-primary [font-stretch:80%]">{i + 1}</span>
                <h3 className="text-[19px] font-semibold">{t(title)}</h3>
                <p className="max-w-[60ch] text-muted-foreground">{t(body)}</p>
              </li>
            ))}
          </ol>
          <p className="mt-6 flex items-center gap-3 text-[17px] font-semibold">
            <PhoneIcon aria-hidden className="size-5 shrink-0 text-primary" /> {t("l_stepPhone")}
          </p>
        </section>

        <section aria-labelledby="eng" className="border-t bg-card">
          <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 lg:py-24">
            <h2 id="eng" className="text-[28px] font-bold sm:text-[34px]">{t("l_engTitle")}</h2>
            <dl className="mt-8 grid border-t sm:grid-cols-2 sm:gap-x-12">
              {eng.map(([title, body]) => (
                <div key={title} className="border-b py-5">
                  <dt className="text-[19px] font-semibold">{t(title)}</dt>
                  <dd className="mt-1 max-w-[60ch] text-muted-foreground">{t(body)}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section aria-labelledby="arch" className="bg-ink-panel text-[#efe7d3]">
          <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8">
            <h2 id="arch" className="text-[28px] font-bold sm:text-[34px]">{t("l_archTitle")}</h2>
            <ol className="mt-8 flex flex-col items-stretch gap-2 md:flex-row md:items-center md:gap-3">
              {arch.map(({ icon: Icon, name, tech }, i) => (
                <li key={name} className="contents">
                  {i > 0 && <ArrowRightIcon aria-hidden className="size-5 shrink-0 self-center rotate-90 text-turmeric md:rotate-0" />}
                  <div className="flex flex-1 items-start gap-3 rounded-md border border-[#efe7d3]/25 px-4 py-4">
                    <Icon aria-hidden className="mt-0.5 size-5 shrink-0 text-turmeric" />
                    <div>
                      <p className="font-semibold">{t(name)}</p>
                      <p lang="en" className="text-sm text-[#c9cfdd]">{tech}</p>
                    </div>
                  </div>
                </li>
              ))}
            </ol>
            <a href={REPO} className="mt-8 inline-flex min-h-11 items-center gap-2 font-semibold underline underline-offset-4 outline-offset-4 focus-visible:outline-turmeric">
              {t("l_repo")} <ArrowRightIcon aria-hidden className="size-4" />
            </a>
          </div>
        </section>

        <section className="mx-auto flex max-w-6xl flex-col items-start gap-6 px-5 py-16 sm:px-8 md:flex-row md:items-center md:justify-between lg:py-20">
          <p className="font-heading text-[28px] font-bold leading-tight [font-stretch:82%] sm:text-[34px]">{t("l_closeTitle")}</p>
          <Link href="/try" className={`${primaryCta} shrink-0 bg-primary text-primary-foreground hover:bg-primary/85`}>
            <MicIcon aria-hidden className="size-5" /> {t("l_ctaTry")}
          </Link>
        </section>
      </main>

      <footer className="border-t">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-6 text-sm text-muted-foreground sm:px-8">
          <span>VaaniDesk · {t("tagline")}</span>
          <a href={REPO} className="inline-flex min-h-11 items-center underline underline-offset-4">{t("l_github")}</a>
        </div>
      </footer>
    </>
  );
}
