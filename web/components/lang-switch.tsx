"use client";

import { setUiLang, useT, type UiLang } from "@/lib/i18n";

// English / ગુજરાતી toggle for the builder's own text; sits on the crimson rail, so it inherits the rail colours.
export function LangSwitch({ className = "" }: { className?: string }) {
  const { t, lang } = useT();
  return (
    <div role="group" aria-label={t("uiLang")} className={`inline-flex overflow-hidden rounded-md border border-current/35 text-xs font-semibold ${className}`}>
      {([["en", "English"], ["gu", "ગુજરાતી"]] as [UiLang, string][]).map(([l, label]) => (
        <button
          key={l}
          type="button"
          lang={l}
          aria-pressed={lang === l}
          onClick={() => setUiLang(l)}
          className={`min-h-10 px-2.5 sm:min-h-8 outline-offset-[-2px] focus-visible:outline-2 focus-visible:outline-current ${lang === l ? "bg-black/25" : "hover:bg-black/10"}`}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
