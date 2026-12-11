import { Suspense } from "react";
import { AppShell } from "@/components/app-shell";

// The shell reads the pathname, which is dynamic on /agents/[slug]; stream it behind a rail-shaped fallback.
function ShellFallback() {
  return (
    <div className="min-h-dvh md:grid md:grid-cols-[248px_1fr]" aria-busy="true">
      <div className="h-14 border-b-4 border-turmeric bg-rail md:h-dvh md:border-b-0 md:border-r-[6px]" />
    </div>
  );
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <Suspense fallback={<ShellFallback />}>
      <AppShell>{children}</AppShell>
    </Suspense>
  );
}
