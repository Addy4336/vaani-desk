"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ChevronRightIcon, PlusIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/app-shell";
import { listAgents } from "@/lib/agents-store";
import type { AgentConfig } from "@/lib/agent";
import { useT } from "@/lib/i18n";

export default function AgentsPage() {
  const [agents, setAgents] = useState<AgentConfig[] | null | "error">(null);
  const { t } = useT();
  useEffect(() => {
    listAgents().then(setAgents, () => setAgents("error"));
  }, []);

  return (
    <>
      <PageHeader title={t("yourAgents")}>
        <Button asChild size="sm"><Link href="/agents/new"><PlusIcon /> {t("newAgent")}</Link></Button>
      </PageHeader>
      <div className="max-w-3xl px-4 py-6 md:px-10">
        <div className="rounded-md border bg-card">
          {agents === null ? (
            <div aria-busy="true" aria-label={t("loadingAgents")}>
              {[0, 1].map((k) => <div key={k} className="border-b border-hairline-soft px-4 py-4 last:border-0"><Skeleton className="h-4 w-1/2 bg-muted" /></div>)}
            </div>
          ) : agents === "error" ? (
            <div className="px-4 py-8" role="alert">
              <p className="font-semibold">{t("agentsErr")}</p>
              <p className="mt-1 text-sm text-muted-foreground">{t("checkNet")}</p>
            </div>
          ) : agents.length === 0 ? (
            <div className="px-4 py-8">
              <p className="font-semibold">{t("noAgents")}</p>
              <p className="mt-1 text-sm text-muted-foreground">{t("noAgentsBody")}</p>
              <Button asChild className="mt-4"><Link href="/agents/new">{t("buildFirst")}</Link></Button>
            </div>
          ) : (
            <ul>
              {agents.map((a) => (
                <li key={a.id} className="border-b border-hairline-soft last:border-0">
                  <Link href={`/agents/${a.id}`} className="flex items-center gap-3 px-4 py-3.5 outline-offset-[-2px] hover:bg-muted/60">
                    <span className="grid flex-1 gap-0.5">
                      <span className="font-heading text-lg font-bold [font-stretch:85%]">{a.name || a.id}</span>
                      <span className="text-sm text-muted-foreground">{a.kind}</span>
                    </span>
                    <ChevronRightIcon aria-hidden className="size-4 text-muted-foreground" />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </>
  );
}
