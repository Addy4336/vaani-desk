import Link from "next/link";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/app-shell";

export function ComingSoon({ title, body }: { title: string; body: string }) {
  return (
    <>
      <PageHeader title={title} />
      <div className="max-w-3xl px-4 py-6 md:px-10">
        <div className="rounded-md border bg-card px-4 py-8">
          <p className="font-semibold">Coming soon</p>
          <p className="mt-1 max-w-prose text-sm text-muted-foreground">{body}</p>
          <Button asChild variant="outline" className="mt-4"><Link href="/agents">Back to your agents</Link></Button>
        </div>
      </div>
    </>
  );
}
