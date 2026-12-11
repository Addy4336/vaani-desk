"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { listAgents } from "@/lib/agents-store";

export default function Home() {
  const router = useRouter();
  useEffect(() => {
    listAgents().then((list) => router.replace(list.length ? `/agents/${list[0].id}` : "/agents/new"));
  }, [router]);
  return <p className="p-10 text-muted-foreground" role="status">Opening your day register…</p>;
}
