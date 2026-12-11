"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { LogOutIcon, MenuIcon, MoonIcon, SunIcon } from "lucide-react";
import { useTheme } from "next-themes";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { listAgents } from "@/lib/agents-store";
import { supabase } from "@/lib/supabase";
import type { AgentConfig } from "@/lib/agent";

// agent: the open agent; null when the organisation has none; undefined while loading or if the list failed.
function Rail({ agent, onNavigate }: { agent: AgentConfig | null | undefined; onNavigate?: () => void }) {
  const path = usePathname();
  const router = useRouter();
  const setup = agent ? `/agents/${agent.id}` : agent === null ? "/agents/new" : "/agents";
  const nav = [
    { href: setup, label: "Agent setup" },
    { href: agent ? `${setup}#test-call` : setup, label: "Test call" },
    { href: "/calls", label: "Calls" },
    { href: "/bookings", label: "Bookings" },
    { href: "/phone-number", label: "Phone number" },
    { href: "/settings", label: "Settings" },
  ];
  return (
    <div className="flex h-full flex-col py-7 text-rail-foreground">
      <div className="px-6 pb-7">
        <Link href="/" className="font-heading text-[26px] font-extrabold leading-none [font-stretch:80%]" onClick={onNavigate}>
          VaaniDesk
        </Link>
        <p className="mt-1.5 text-xs opacity-80">AI receptionist, Gujarati · Hindi · English</p>
      </div>
      <Link href="/agents" onClick={onNavigate} className="mx-4 mb-6 block rounded-md border border-rail-foreground/35 p-3.5 outline-offset-2 hover:bg-black/10 focus-visible:outline-rail-foreground">
        {agent ? (
          <>
            <p className="font-heading text-[17px] font-bold leading-tight [font-stretch:85%]">{agent.name}</p>
            <p className="truncate text-[13px] opacity-85">{agent.address.split(",").slice(-2).join(",").trim() || agent.kind}</p>
          </>
        ) : (
          <p className="text-[13px] opacity-85">{agent === null ? "No agent yet. Pick a template to start." : "Your agents"}</p>
        )}
        <p className="mt-1.5 text-xs underline underline-offset-2 opacity-85">All agents</p>
      </Link>
      <nav aria-label="Main">
        {nav.map((n) => {
          const on = n.label === "Agent setup" ? path.startsWith("/agents") : path === n.href;
          return (
            <Link
              key={n.label}
              href={n.href}
              onClick={onNavigate}
              aria-current={on ? "page" : undefined}
              className={`flex items-center px-6 py-2.5 font-medium outline-offset-[-2px] hover:bg-black/10 focus-visible:outline-rail-foreground ${on ? "bg-black/20" : ""}`}
            >
              {/* full-height marker on the active row, the rail's own turmeric */}
              <span aria-hidden className={`-ml-6 mr-5 h-6 w-1 ${on ? "bg-turmeric" : ""}`} />
              {n.label}
            </Link>
          );
        })}
      </nav>
      <div className="mt-auto grid gap-2 px-6 pt-6 text-xs">
        <p className="opacity-85">Free plan · browser test calls</p>
        <div className="flex items-center justify-between gap-2">
          <Button
            variant="ghost"
            size="sm"
            className="-ml-2 text-rail-foreground hover:bg-black/15 hover:text-rail-foreground"
            onClick={async () => { await supabase.auth.signOut(); router.replace("/login"); }}
          >
            <LogOutIcon /> Sign out
          </Button>
          <ThemeToggle />
        </div>
      </div>
    </div>
  );
}

function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  const dark = resolvedTheme === "dark";
  return (
    <Button
      variant="ghost"
      size="icon-sm"
      className="text-rail-foreground hover:bg-black/15 hover:text-rail-foreground"
      aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
      onClick={() => setTheme(dark ? "light" : "dark")}
    >
      {dark ? <SunIcon /> : <MoonIcon />}
    </Button>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const [agent, setAgent] = useState<AgentConfig | null | undefined>(undefined);
  const [open, setOpen] = useState(false);
  const path = usePathname();

  useEffect(() => {
    const slug = path.match(/^\/agents\/([a-z0-9_]+)/)?.[1];
    // no agent open: a neutral "Your agents" card (undefined), not the newest agent
    listAgents().then((list) => setAgent(list.find((a) => a.id === slug) ?? (list.length ? undefined : null)), () => setAgent(undefined));
  }, [path]);

  return (
    <div className="min-h-dvh md:grid md:grid-cols-[248px_1fr]">
      <aside className="sticky top-0 hidden h-dvh border-r-[6px] border-turmeric bg-rail md:block">
        <Rail agent={agent} />
      </aside>
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b-4 border-turmeric bg-rail px-4 text-rail-foreground md:hidden">
        <Link href="/" className="font-heading text-[22px] font-extrabold [font-stretch:80%]">VaaniDesk</Link>
        <Sheet open={open} onOpenChange={setOpen}>
          <SheetTrigger asChild>
            <Button variant="ghost" size="icon" aria-label="Open menu" className="text-rail-foreground hover:bg-black/15 hover:text-rail-foreground">
              <MenuIcon />
            </Button>
          </SheetTrigger>
          <SheetContent side="left" className="w-[280px] border-r-[6px] border-turmeric bg-rail p-0 text-rail-foreground">
            <SheetTitle className="sr-only">Menu</SheetTitle>
            <Rail agent={agent} onNavigate={() => setOpen(false)} />
          </SheetContent>
        </Sheet>
      </header>
      <main className="min-w-0">{children}</main>
    </div>
  );
}

function DateLine() {
  const date = new Intl.DateTimeFormat("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric", timeZone: "Asia/Kolkata" }).format(new Date());
  return <p className="label-caps text-primary" suppressHydrationWarning>{date} · Day register</p>;
}

export function PageHeader({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <header className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 border-b px-5 pb-4 pt-6 md:px-10">
      <h1 className="text-[28px] font-bold leading-none md:text-[34px]">{title}</h1>
      <div className="flex items-center gap-4">
        {children}
        <Suspense fallback={<p className="label-caps text-primary">Day register</p>}><DateLine /></Suspense>
      </div>
    </header>
  );
}
