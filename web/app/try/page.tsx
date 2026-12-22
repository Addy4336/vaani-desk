"use client";

import Link from "next/link";
import { ArrowRightIcon } from "lucide-react";
import { TestCallPanel } from "@/components/test-call-panel";
import { useBotStatus, useTestCall } from "@/lib/use-test-call";
import { LangSwitch } from "@/components/lang-switch";
import { useT } from "@/lib/i18n";

// Public demo for signed-out visitors: talks to the built-in demo agent; reads nothing from Supabase, so all text is fixed here.
const phrases = [
  { lang: "gu", text: "કાલે સાંજે પાંચ વાગ્યે ચેક-અપ માટે એપોઇન્ટમેન્ટ જોઈએ છે." },
  { lang: "hi", text: "क्या आप हिंदी में बात कर सकते हैं? मेरा नाम रमेश है।" },
  { lang: "en", text: "What are your clinic timings on Saturday?" },
  { lang: "hi", text: "हाँ, सही है। बुक कर दीजिए।" },
] as const;

// Sample booking with the demo clinic, shown so visitors without a microphone see a whole call; gloss = English meaning.
const sample = [
  { agent: true, lang: "gu", text: "નમસ્તે, ડૉક્ટર શાહ ડેન્ટલ ક્લિનિકમાં આપનું સ્વાગત છે. હું અપોઇન્ટમેન્ટમાં મદદ કરી શકું છું. કહો, શું જોઈએ?", gloss: "Hello, welcome to Dr Shah Dental Clinic. I can help with appointments. What do you need?" },
  { agent: false, lang: "gu", text: "નમસ્તે, મારે કાલે સાંજે પાંચ વાગ્યે ચેકઅપ અને ક્લીનિંગ માટે એપોઇન્ટમેન્ટ જોઈએ છે.", gloss: "Hello, I want an appointment for a check-up and cleaning tomorrow at 5 pm." },
  { agent: true, lang: "gu", text: "આપનું નામ શું છે?", gloss: "What is your name?" },
  { agent: false, lang: "hi", text: "मेरा नाम आदित्य है।", gloss: "My name is Aditya." },
  { agent: true, lang: "gu", text: "તો આદિત્ય, ચેકઅપ અને ક્લીનિંગ માટે કાલે સાંજે પાંચ વાગ્યે અપોઇન્ટમેન્ટ રાખું? હા કહેશો તો પાક્કું કરી દઉં.", gloss: "So Aditya, shall I book check-up and cleaning tomorrow at 5 pm? Say yes and I will confirm it." },
  { agent: false, lang: "en", text: "Yes, that is correct.", gloss: "" },
  { agent: true, lang: "gu", text: "બરાબર આદિત્ય, ચેકઅપ અને ક્લીનિંગ માટે કાલે સાંજે પાંચ વાગ્યે અપોઇન્ટમેન્ટ પાક્કી થઈ ગઈ છે. બીજું કંઈ મદદ કરી શકું?", gloss: "Done Aditya, your check-up and cleaning is booked for tomorrow at 5 pm. Anything else?" },
] as const;

export default function TryPage() {
  const { call, start, end, tapToHear } = useTestCall("dr_shah_dental");
  const { bot, recheck } = useBotStatus();
  const { t } = useT();

  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-10 focus:rounded-md focus:bg-card focus:px-3 focus:py-2 focus:text-foreground">{t("skipToContent")}</a>
      <main className="grid min-h-dvh lg:grid-cols-[minmax(320px,40%)_1fr]">
        <section className="flex flex-col gap-8 bg-rail px-5 py-8 text-rail-foreground sm:px-8 lg:justify-between lg:border-r-[6px] lg:border-turmeric lg:px-12 lg:py-14">
          <div className="flex items-center justify-between gap-4">
            <Link href="/login" className="font-heading text-[26px] font-extrabold [font-stretch:80%]">VaaniDesk</Link>
            <Link href="/login" className="inline-flex min-h-11 items-center gap-1 text-sm font-medium underline underline-offset-4 outline-offset-4 focus-visible:outline-rail-foreground">
              {t("buildOwn")} <ArrowRightIcon aria-hidden className="size-4" />
            </Link>
          </div>
          <div className="max-w-md">
            <p className="label-caps opacity-85">{t("liveDemo")}</p>
            <h1 className="mt-2 text-[34px] font-bold leading-[1.05] sm:text-[44px]">{t("tryTitle")}</h1>
            <p className="mt-3 text-[17px] opacity-85">{t("trySub")}</p>
            <LangSwitch className="mt-5" />
          </div>
          <p lang="gu" className="hidden text-[15px] opacity-80 lg:block">નમસ્તે · नमस्ते · Hello</p>
        </section>

        <section id="main" className="grid content-start gap-8 px-5 py-8 sm:px-8 xl:grid-cols-2 lg:px-12 lg:py-14">
          {/* first in the DOM so phones see the call panel before the tips; from xl it is placed in the right column (narrower, two columns squash the tips) */}
          <div className="xl:sticky xl:top-14 xl:col-start-2 xl:row-span-2 xl:row-start-1 xl:h-[min(640px,calc(100dvh-7rem))]">
            <TestCallPanel {...call} voiceLabel={t("demoVoice")} onStart={() => void start()} onEnd={() => void end()} onTapToHear={() => void tapToHear()} bot={bot} onRecheck={recheck} />
          </div>

          <div className="max-w-prose">
            <p className="label-caps text-primary">{t("whatToTry")}</p>
            <p className="mt-2 text-[19px] font-semibold leading-snug">{t("tryTask")}</p>
            <p className="mt-2 text-sm text-muted-foreground">{t("tryNote")}</p>
          </div>

          <div className="max-w-prose">

            <h2 className="label-caps text-primary">{t("thingsToSay")}</h2>
            <ul className="mt-2 rounded-md border bg-card">
              {phrases.map((p, i) => (
                <li key={i} className="border-b border-hairline-soft px-4 py-3 last:border-0">
                  <span className="flex items-center justify-between gap-2">
                    <span className="text-xs text-muted-foreground">{t(p.lang)}</span>
                    <abbr title={t(p.lang)} className="rounded-sm border px-1.5 font-heading text-[11px] font-semibold uppercase no-underline">{p.lang}</abbr>
                  </span>
                  <span lang={p.lang} className="block text-[15px] leading-relaxed">{p.text}</span>
                </li>
              ))}
            </ul>
            <h2 className="label-caps mt-8 text-primary">{t("hearTitle")}</h2>
            <p className="mt-1 text-sm text-muted-foreground">{t("hearSub")}</p>
            <ol aria-label={t("transcript")} className="mt-2 rounded-md border bg-card px-4">
              {sample.map((l, i) => (
                <li key={i} className="border-b border-hairline-soft py-2.5 last:border-0">
                  <span className="flex items-center justify-between gap-2">
                    <span className={`label-caps text-[11px] ${l.agent ? "text-primary" : "text-muted-foreground"}`}>{l.agent ? t("agent") : t("caller")}</span>
                    <abbr title={t(l.lang)} className="rounded-sm border px-1.5 font-heading text-[11px] font-semibold uppercase no-underline">{l.lang}</abbr>
                  </span>
                  <span lang={l.lang} className="block text-[15px] leading-relaxed">{l.text}</span>
                  {l.gloss && <span lang="en" className="block text-xs text-muted-foreground">{l.gloss}</span>}
                </li>
              ))}
            </ol>
            <div className="relative mt-3 rounded-md border border-posted bg-card px-3.5 pb-3 pt-3 [border-bottom:4px_double_var(--primary)]" role="note" aria-label={t("bookingPosted")}>
              <p className="pr-24 font-semibold">{t("sampleName")} · {t("sampleSvc")}</p>
              <p className="text-[13px] text-muted-foreground">{t("sampleWhen")} · {t("confirmedYes")}</p>
              <span className="stamp-text absolute right-3 top-2.5 rounded-sm border-2 border-turmeric px-2 py-0.5 font-heading text-xs font-extrabold tracking-[0.12em] text-[#8a5a00] dark:text-turmeric">{t("posted")}</span>
            </div>
            <p className="mt-6 text-sm text-muted-foreground">
              {t("wantOne")}{" "}
              <Link href="/login" className="font-medium text-foreground underline underline-offset-2">{t("buildOwnAgent")}</Link> {t("withYours")}
            </p>
          </div>
        </section>
      </main>
    </>
  );
}
