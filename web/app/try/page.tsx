"use client";

import Link from "next/link";
import { ArrowRightIcon } from "lucide-react";
import { TestCallPanel } from "@/components/test-call-panel";
import { useTestCall } from "@/lib/use-test-call";
import { LangSwitch } from "@/components/lang-switch";
import { useT } from "@/lib/i18n";

// Public demo for signed-out visitors: talks to the built-in demo agent; reads nothing from Supabase, so all text is fixed here.
const phrases = [
  { lang: "gu", text: "કાલે સાંજે પાંચ વાગ્યે ચેક-અપ માટે એપોઇન્ટમેન્ટ જોઈએ છે." },
  { lang: "hi", text: "क्या आप हिंदी में बात कर सकते हैं? मेरा नाम रमेश है।" },
  { lang: "en", text: "What are your clinic timings on Saturday?" },
  { lang: "hi", text: "हाँ, सही है। बुक कर दीजिए।" },
] as const;

export default function TryPage() {
  const { call, start, end, tapToHear } = useTestCall("dr_shah_dental");
  const { t } = useT();

  return (
    <main className="grid min-h-dvh lg:grid-cols-[minmax(320px,40%)_1fr]">
      <section className="flex flex-col gap-8 bg-rail px-5 py-8 text-rail-foreground sm:px-8 lg:justify-between lg:border-r-[6px] lg:border-turmeric lg:px-12 lg:py-14">
        <div className="flex items-center justify-between gap-4">
          <Link href="/login" className="font-heading text-[26px] font-extrabold [font-stretch:80%]">VaaniDesk</Link>
          <Link href="/login" className="inline-flex items-center gap-1 text-sm font-medium underline underline-offset-4 outline-offset-4 focus-visible:outline-rail-foreground">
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

      <section className="grid content-start gap-8 px-5 py-8 sm:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(320px,400px)] lg:px-12 lg:py-14">
        <div className="max-w-prose">
          <p className="label-caps text-primary">{t("whatToTry")}</p>
          <p className="mt-2 text-[19px] font-semibold leading-snug">{t("tryTask")}</p>
          <p className="mt-2 text-sm text-muted-foreground">{t("tryNote")}</p>
        </div>

        <div className="lg:sticky lg:top-14 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:h-[min(640px,calc(100dvh-7rem))]">
          <TestCallPanel {...call} voiceLabel={t("demoVoice")} onStart={() => void start()} onEnd={() => void end()} onTapToHear={() => void tapToHear()} />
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
          <p className="mt-6 text-sm text-muted-foreground">
            {t("wantOne")}{" "}
            <Link href="/login" className="font-medium text-foreground underline underline-offset-2">{t("buildOwnAgent")}</Link> {t("withYours")}
          </p>
        </div>
      </section>
    </main>
  );
}
