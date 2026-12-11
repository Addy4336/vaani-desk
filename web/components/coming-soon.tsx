import Link from "next/link";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/app-shell";

export function ComingSoon({ title, milestone, body, columns }: { title: string; milestone: string; body: string; columns: string[] }) {
  return (
    <>
      <PageHeader title={title} />
      <div className="max-w-3xl px-4 py-6 md:px-10">
        <div className="rounded-md border bg-card">
          <div className="flex items-center justify-between border-b px-4 py-2.5">
            <h2 className="label-caps text-primary [font-stretch:100%]">{title}</h2>
            <span className="rounded-sm border px-2 text-xs font-semibold text-muted-foreground">Coming in {milestone}</span>
          </div>
          <div className="grid border-b border-hairline-soft px-4 py-2 text-xs font-semibold text-muted-foreground" style={{ gridTemplateColumns: `repeat(${columns.length}, minmax(0, 1fr))` }}>
            {columns.map((c) => <span key={c}>{c}</span>)}
          </div>
          <div className="px-4 py-8">
            <p className="font-semibold">Nothing posted on this page yet</p>
            <p className="mt-1 max-w-prose text-sm text-muted-foreground">{body}</p>
            <Button asChild variant="outline" className="mt-4"><Link href="/">Back to agent setup</Link></Button>
          </div>
        </div>
      </div>
    </>
  );
}
