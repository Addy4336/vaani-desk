"use client";

import { useT } from "@/lib/i18n";

// Four lines of the /try sample booking (gu -> hi -> gu read-back -> en yes); text is agent content, so it is not translated.
const lines = [
  { agent: false, lang: "gu", text: "નમસ્તે, મારે કાલે સાંજે પાંચ વાગ્યે ચેકઅપ માટે એપોઇન્ટમેન્ટ જોઈએ છે." },
  { agent: false, lang: "hi", text: "मेरा नाम आदित्य है।" },
  { agent: true, lang: "gu", text: "તો આદિત્ય, કાલે સાંજે પાંચ વાગ્યે ચેકઅપ રાખું? હા કહેશો તો પાક્કું કરી દઉં." },
  { agent: false, lang: "en", text: "Yes, that is correct." },
] as const;

// The ruled register page in the hero: lines arrive one by one, then the booking is stamped (static under reduced motion).
export function SampleCall() {
  const { t } = useT();
  return (
    <figure className="rounded-md border border-hairline-soft bg-card text-card-foreground">
      <figcaption className="label-caps border-b px-4 py-3 text-primary">{t("l_sample")}</figcaption>
      <ol aria-label={t("transcript")} className="px-4">
        {lines.map((l, i) => (
          <li key={i} className="line-in border-b border-hairline-soft py-3" style={{ animationDelay: `${300 + i * 450}ms` }}>
            <span className="flex items-center justify-between gap-2">
              <span className={`label-caps text-[11px] ${l.agent ? "text-primary" : "text-muted-foreground"}`}>{l.agent ? t("agent") : t("caller")}</span>
              <abbr title={t(l.lang)} className="rounded-sm border px-1.5 font-heading text-[11px] font-semibold uppercase no-underline">{l.lang}</abbr>
            </span>
            <span lang={l.lang} className="mt-1 block text-[15px] leading-relaxed">{l.text}</span>
          </li>
        ))}
      </ol>
      <div className="relative px-4 py-4" role="note" aria-label={t("bookingPosted")}>
        <p className="pr-24 font-semibold">{t("sampleName")} · {t("sampleSvc")}</p>
        <p className="text-[13px] text-muted-foreground">{t("sampleWhen")}</p>
        <span className="stamp stamp-text absolute right-4 top-4 rounded-sm border-2 border-turmeric px-2 py-0.5 font-heading text-xs font-extrabold tracking-[0.12em] text-[#8a5a00] dark:text-turmeric" style={{ animationDelay: "2200ms" }}>
          {t("posted")}
        </span>
      </div>
    </figure>
  );
}
