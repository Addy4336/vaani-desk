import type { Metadata } from "next";
import { DocTitle } from "@/components/doc-title";

export const metadata: Metadata = { title: "Calls" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <DocTitle k="navCalls" />
      {children}
    </>
  );
}
