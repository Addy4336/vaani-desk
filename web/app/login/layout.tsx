import type { Metadata } from "next";
import { DocTitle } from "@/components/doc-title";

export const metadata: Metadata = { title: "Sign in" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <DocTitle k="signIn" />
      {children}
    </>
  );
}
