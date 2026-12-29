"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRightIcon } from "lucide-react";
import { TestCallPanel } from "@/components/test-call-panel";
import { useBotStatus, useTestCall } from "@/lib/use-test-call";
import { LangSwitch } from "@/components/lang-switch";
import type { Lang } from "@/lib/agent";
import { useT } from "@/lib/i18n";

// Public demo for signed-out visitors: talks to the built-in demo agent; reads nothing from Supabase, so all text is fixed here.
// One set per call language: the agent speaks the picked language for the whole call. gloss = English meaning.
const picks = [["gu", "ગુજરાતી"], ["hi", "हिन्दी"], ["en", "English"]] as const;

const phrases: Record<Lang, { text: string; gloss?: string }[]> = {
  gu: [
    { text: "ચેકઅપ અને ક્લીનિંગના કેટલા થશે?", gloss: "How much is a check-up and cleaning?" },
    { text: "કાલે સાંજે પાંચ વાગ્યે ચેકઅપ માટે એપોઇન્ટમેન્ટ જોઈએ છે.", gloss: "I want an appointment for a check-up tomorrow at 5 in the evening." },
    { text: "મારું નામ રમેશ છે.", gloss: "My name is Ramesh." },
    { text: "હા, બુક કરી દો.", gloss: "Yes, book it." },
  ],
  hi: [
    { text: "चेकअप और क्लीनिंग के कितने पैसे लगेंगे?", gloss: "How much is a check-up and cleaning?" },
    { text: "कल शाम पाँच बजे चेकअप के लिए अपॉइंटमेंट चाहिए।", gloss: "I want an appointment for a check-up tomorrow at 5 in the evening." },
    { text: "मेरा नाम रमेश है।", gloss: "My name is Ramesh." },
    { text: "हाँ, बुक कर दीजिए।", gloss: "Yes, book it." },
  ],
  en: [
    { text: "How much is a check-up and cleaning?" },
    { text: "I want an appointment for a check-up tomorrow at 5 in the evening." },
    { text: "My name is Ramesh." },
    { text: "Yes, book it." },
  ],
};

// Sample booking with the demo clinic, shown so visitors without a microphone see a whole call. Agent and caller take turns, agent first.
const sample: Record<Lang, { text: string; gloss?: string }[]> = {
  gu: [
    { text: "નમસ્તે, ડૉક્ટર શાહ ડેન્ટલ ક્લિનિકમાં આપનું સ્વાગત છે. હું અપોઇન્ટમેન્ટમાં મદદ કરી શકું છું. કહો, શું જોઈએ?", gloss: "Hello, welcome to Dr Shah Dental Clinic. I can help with appointments. What do you need?" },
    { text: "નમસ્તે, મારે કાલે સાંજે પાંચ વાગ્યે ચેકઅપ અને ક્લીનિંગ માટે એપોઇન્ટમેન્ટ જોઈએ છે.", gloss: "Hello, I want an appointment for a check-up and cleaning tomorrow at 5 pm." },
    { text: "આપનું નામ શું છે?", gloss: "What is your name?" },
    { text: "મારું નામ આદિત્ય છે.", gloss: "My name is Aditya." },
    { text: "તો આદિત્ય, ચેકઅપ અને ક્લીનિંગ માટે કાલે સાંજે પાંચ વાગ્યે અપોઇન્ટમેન્ટ રાખું? હા કહેશો તો પાક્કું કરી દઉં.", gloss: "So Aditya, shall I book check-up and cleaning tomorrow at 5 pm? Say yes and I will confirm it." },
    { text: "હા, બરાબર છે.", gloss: "Yes, that is correct." },
    { text: "બરાબર આદિત્ય, ચેકઅપ અને ક્લીનિંગ માટે કાલે સાંજે પાંચ વાગ્યે અપોઇન્ટમેન્ટ પાક્કી થઈ ગઈ છે. બીજું કંઈ મદદ કરી શકું?", gloss: "Done Aditya, your check-up and cleaning is booked for tomorrow at 5 pm. Anything else?" },
  ],
  hi: [
    { text: "नमस्ते, डॉक्टर शाह डेंटल क्लिनिक में आपका स्वागत है। अपॉइंटमेंट में मदद के लिए मैं यहाँ हूँ। बताइए, क्या चाहिए?", gloss: "Hello, welcome to Dr Shah Dental Clinic. I am here to help with appointments. What do you need?" },
    { text: "नमस्ते, मुझे कल शाम पाँच बजे चेकअप और क्लीनिंग के लिए अपॉइंटमेंट चाहिए।", gloss: "Hello, I want an appointment for a check-up and cleaning tomorrow at 5 pm." },
    { text: "आपका नाम क्या है?", gloss: "What is your name?" },
    { text: "मेरा नाम आदित्य है।", gloss: "My name is Aditya." },
    { text: "तो आदित्य, चेकअप और क्लीनिंग के लिए कल शाम पाँच बजे बुकिंग रखूँ? हाँ कहेंगे तो पक्का कर दूँ।", gloss: "So Aditya, shall I book check-up and cleaning tomorrow at 5 pm? Say yes and I will confirm it." },
    { text: "हाँ, सही है।", gloss: "Yes, that is correct." },
    { text: "ठीक है आदित्य, चेकअप और क्लीनिंग के लिए कल शाम पाँच बजे बुकिंग पक्की हो गई है। और कुछ मदद चाहिए?", gloss: "Done Aditya, your check-up and cleaning is booked for tomorrow at 5 pm. Anything else?" },
  ],
  en: [
    { text: "Hello, welcome to Dr Shah Dental Clinic. I can help you book an appointment. How can I help?" },
    { text: "Hello, I want an appointment for a check-up and cleaning tomorrow at 5 in the evening." },
    { text: "May I have your name, please?" },
    { text: "My name is Aditya." },
    { text: "So Aditya, a booking for Check-up and cleaning tomorrow at 5:00 PM. Shall I confirm it? Say yes and I will." },
    { text: "Yes, that is correct." },
    { text: "Done, Aditya: Check-up and cleaning tomorrow at 5:00 PM is booked. Anything else I can help with?" },
  ],
};

export default function TryPage() {
  const [lang, setLang] = useState<Lang>("gu");
  const { call, start, end, tapToHear } = useTestCall("dr_shah_dental", lang);
  const { bot, phone, recheck } = useBotStatus();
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
          <div className="flex flex-col gap-5 xl:sticky xl:top-14 xl:col-start-2 xl:row-span-2 xl:row-start-1 xl:h-[min(640px,calc(100dvh-7rem))]">
            <fieldset disabled={call.state === "connecting" || call.state === "live"} className="disabled:opacity-60">
              <legend className="label-caps mb-2 text-primary">{t("callLang")}</legend>
              <div className="grid grid-cols-3 overflow-hidden rounded-md border bg-card">
                {picks.map(([l, label]) => (
                  <label key={l} className={`flex min-h-11 items-center justify-center gap-2 border-r border-hairline-soft px-2 text-[15px] font-semibold last:border-0 has-[:enabled]:cursor-pointer has-[:focus-visible]:outline-2 has-[:focus-visible]:-outline-offset-2 has-[:focus-visible]:outline-ring ${lang === l ? "bg-muted" : "has-[:enabled]:hover:bg-muted/60"}`}>
                    <input type="radio" name="call-lang" value={l} checked={lang === l} onChange={() => setLang(l)} className="size-4 shrink-0 accent-primary" />
                    <span lang={l}>{label}</span>
                  </label>
                ))}
              </div>
            </fieldset>
            <TestCallPanel {...call} voiceLabel={t("demoVoice")} onStart={() => void start()} onEnd={() => void end()} onTapToHear={() => void tapToHear()} bot={bot} onRecheck={recheck} />
          </div>

          <div className="max-w-prose">
            <p className="label-caps text-primary">{t("whatToTry")}</p>
            <p className="mt-2 text-[19px] font-semibold leading-snug">{t("tryTask", { lang: t(lang) })}</p>
            <p className="mt-2 text-sm text-muted-foreground">{t("tryNote")}</p>
            {bot === "up" && phone && (
              <p className="mt-4 rounded-md border bg-card px-4 py-3 text-sm">
                {t("orPhone")}{" "}
                <a href={`tel:${phone}`} className="inline-flex min-h-11 items-center font-heading text-lg font-bold underline underline-offset-4">{phone}</a>
                <span className="block text-muted-foreground">{t("orPhoneNote")}</span>
              </p>
            )}
          </div>

          <div className="max-w-prose">

            <h2 className="label-caps text-primary">{t("thingsToSay")}</h2>
            <ul className="mt-2 rounded-md border bg-card">
              {phrases[lang].map((p) => (
                <li key={p.text} className="border-b border-hairline-soft px-4 py-3 last:border-0">
                  <span lang={lang} className="block text-[15px] leading-relaxed">{p.text}</span>
                  {p.gloss && <span lang="en" className="block text-xs text-muted-foreground">{p.gloss}</span>}
                </li>
              ))}
            </ul>
            <h2 className="label-caps mt-8 text-primary">{t("hearTitle")}</h2>
            <p className="mt-1 text-sm text-muted-foreground">{t("hearSub", { lang: t(lang) })}</p>
            <ol aria-label={t("transcript")} className="mt-2 rounded-md border bg-card px-4">
              {sample[lang].map((l, i) => (
                <li key={i} className="border-b border-hairline-soft py-2.5 last:border-0">
                  <span className="flex items-center justify-between gap-2">
                    <span className={`label-caps text-[11px] ${i % 2 === 0 ? "text-primary" : "text-muted-foreground"}`}>{i % 2 === 0 ? t("agent") : t("caller")}</span>
                    <abbr title={t(lang)} className="rounded-sm border px-1.5 font-heading text-[11px] font-semibold uppercase no-underline">{lang}</abbr>
                  </span>
                  <span lang={lang} className="block text-[15px] leading-relaxed">{l.text}</span>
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
