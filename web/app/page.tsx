"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { listAgents } from "@/lib/agents-store";
import { useT } from "@/lib/i18n";

export default function Home() {
  const router = useRouter();
  const { t } = useT();
  useEffect(() => {
    listAgents().then((list) => router.replace(list.length ? `/agents/${list[0].id}` : "/agents/new"));
  }, [router]);
  return <p className="p-10 text-muted-foreground" role="status">{t("opening")}</p>;
}
