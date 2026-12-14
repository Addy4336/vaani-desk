import type { Metadata } from "next";
import { DocTitle } from "@/components/doc-title";

export const metadata: Metadata = { title: "Live demo" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <DocTitle k="liveDemo" />
      {children}
    </>
  );
}
