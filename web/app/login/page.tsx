"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRightIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { InputOTP, InputOTPGroup, InputOTPSlot } from "@/components/ui/input-otp";
import { supabase } from "@/lib/supabase";

export default function LoginPage() {
  return <Suspense><LoginForm /></Suspense>;
}

function LoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  // the emailed link only works in the browser that asked for it; the callback sends other browsers back here
  const [error, setError] = useState(useSearchParams().get("error") === "link" ? "That link only works in the browser where you asked for it. Ask for a new link here, then open it in this browser." : "");

  async function send(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const { error } = await supabase.auth.signInWithOtp({ email: email.trim(), options: { shouldCreateUser: true, emailRedirectTo: `${location.origin}/auth/callback` } });
    setBusy(false);
    if (error) return setError(error.status === 429 ? "Too many codes asked for. Wait a minute and try again." : "Could not send the code. Check the email address.");
    setSent(true);
  }

  async function verify(token: string) {
    setBusy(true);
    setError("");
    const { error } = await supabase.auth.verifyOtp({ email: email.trim(), token, type: "email" });
    setBusy(false);
    if (error) return setError("That code did not match or has expired. Ask for a new one.");
    router.replace("/");
    router.refresh();
  }

  return (
    <main className="grid min-h-dvh md:grid-cols-[minmax(320px,44%)_1fr]">
      <section className="flex flex-col justify-between bg-rail px-8 py-10 text-rail-foreground md:border-r-[6px] md:border-turmeric md:px-12 md:py-14">
        <p className="font-heading text-[28px] font-extrabold [font-stretch:80%]">VaaniDesk</p>
        <div className="my-10 max-w-md md:my-0">
          <h1 className="text-[40px] font-bold leading-[1.05] md:text-[52px]">Your receptionist, in Gujarati, Hindi and English.</h1>
          <p className="mt-4 text-[17px] opacity-85">Build the agent, talk to it in the browser, and it books appointments only after the caller says yes.</p>
        </div>
        <p lang="gu" className="text-[15px] opacity-80">નમસ્તે · नमस्ते · Hello</p>
      </section>

      <section className="flex items-center px-6 py-12 md:px-16">
        <div className="w-full max-w-sm">
          <p className="label-caps text-primary">Sign in</p>
          {!sent ? (
            <form onSubmit={send} className="mt-3 space-y-4">
              <h2 className="text-[30px] font-bold leading-tight">Sign in by email</h2>
              <p className="text-muted-foreground">No password. We email a sign-in link; new emails get a free account.</p>
              <div className="space-y-1.5">
                <Label htmlFor="email">Email</Label>
                <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="h-11 text-base" />
              </div>
              <Button type="submit" disabled={busy || !email.includes("@")} className="h-11 w-full text-base">
                {busy ? "Sending…" : <>Send code <ArrowRightIcon aria-hidden /></>}
              </Button>
            </form>
          ) : (
            <div className="mt-3 space-y-4">
              <h2 className="text-[30px] font-bold leading-tight">Check your email</h2>
              <p className="text-muted-foreground">Sent to <span className="font-semibold text-foreground">{email}</span>. Click the link in it (same browser), or type the 6-digit code if the email shows one.</p>
              <InputOTP maxLength={6} value={code} onChange={setCode} onComplete={verify} disabled={busy} autoFocus aria-label="6-digit code">
                <InputOTPGroup>
                  {Array.from({ length: 6 }, (_, i) => <InputOTPSlot key={i} index={i} className="h-12 w-11 text-lg" />)}
                </InputOTPGroup>
              </InputOTP>
              <div className="flex gap-3">
                <Button onClick={() => verify(code)} disabled={busy || code.length !== 6} className="h-11 flex-1 text-base">{busy ? "Checking…" : "Sign in"}</Button>
                <Button variant="outline" className="h-11" onClick={() => { setSent(false); setCode(""); }}>Change email</Button>
              </div>
            </div>
          )}
          {error && <p role="alert" className="mt-4 text-sm font-medium text-destructive">{error}</p>}
        </div>
      </section>
    </main>
  );
}
