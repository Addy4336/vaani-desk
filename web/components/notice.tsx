import type { AgentConfig } from "@/lib/agent";

// Empty and error states for the Calls and Bookings registers: a title, a line and an optional button.
export function Notice({ title, body, children, alert }: { title: string; body: string; children?: React.ReactNode; alert?: boolean }) {
  return (
    <div className="px-4 py-8" role={alert ? "alert" : undefined}>
      <p className="font-semibold">{title}</p>
      <p className="mt-1 max-w-prose text-sm text-muted-foreground">{body}</p>
      {children}
    </div>
  );
}

// The agent a "make a test call" button opens: the filtered one, else the newest.
export function testCallHref(agents: AgentConfig[], slug?: string | null) {
  const a = agents.find((x) => x.id === slug) ?? agents[0];
  return a ? `/agents/${a.id}#test-call` : "/agents/new";
}
