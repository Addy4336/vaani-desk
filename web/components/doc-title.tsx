"use client";

import { useEffect } from "react";
import { useT, type Key } from "@/lib/i18n";

// Route titles come from server metadata in English; the UI language lives in localStorage, so swap the title on the client.
export function DocTitle({ k }: { k: Key }) {
  const { t, lang } = useT();
  const want = lang === "en" ? null : `${t(k)} · VaaniDesk`;
  useEffect(() => {
    if (!want) return;
    const english = document.title;
    const apply = () => { if (document.title !== want) document.title = want; };
    apply();
    // Next streams the metadata <title> after hydration and would put the English one back
    const mo = new MutationObserver(apply);
    mo.observe(document.head, { subtree: true, childList: true, characterData: true });
    return () => {
      mo.disconnect();
      if (document.title === want) document.title = english; // switched back to English; a new route's title is left alone
    };
  }, [want]);
  return null;
}
