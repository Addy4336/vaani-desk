import { Suspense } from "react";
import { Editor, EditorSkeleton } from "./editor";

export default function AgentPage({ params }: PageProps<"/agents/[slug]">) {
  return (
    <Suspense fallback={<EditorSkeleton />}>
      <Editor params={params} />
    </Suspense>
  );
}
