"use client";

import Link from "next/link";
import { Suspense, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRightIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { InputOTP, InputOTPGroup, InputOTPSlot } from "@/components/ui/input-otp";
import { supabase } from "@/lib/supabase";
import { LangSwitch } from "@/components/lang-switch";
import { useT, type Key } from "@/lib/i18n";

// must equal Supabase Auth > Email > "Email OTP length"
const CODE_LEN = 8;

export default function LoginPage() {
  return <Suspense><LoginForm /></Suspense>;
}

function LoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const { t } = useT();
  const codeInput = useRef<HTMLInputElement>(null);
  // the emailed link only works in the browser that asked for it; the callback sends other browsers back here
  const [error, setError] = useState<Key | "">(useSearchParams().get("error") === "link" ? "err_link" : "");

  async function send(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const { error } = await supabase.auth.signInWithOtp({ email: email.trim(), options: { shouldCreateUser: true, emailRedirectTo: `${location.origin}/auth/callback` } });
    setBusy(false);
    if (error) return setError(error.status === 429 ? "err_tooMany" : "err_send");
    setSent(true);
  }

  async function verify(token: string) {
    setBusy(true);
    setError("");
    const { error } = await supabase.auth.verifyOtp({ email: email.trim(), token, type: "email" });
    setBusy(false);
    if (error) {
      setCode("");
      setError("err_code");
      return setTimeout(() => codeInput.current?.focus()); // after the input is re-enabled
    }
    router.replace("/agents");
    router.refresh();
  }

  return (
    <main className="grid min-h-dvh md:grid-cols-[minmax(320px,44%)_1fr]">
      <section className="flex flex-col justify-between bg-rail px-8 py-10 text-rail-foreground md:border-r-[6px] md:border-turmeric md:px-12 md:py-14">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="font-heading text-[28px] font-extrabold [font-stretch:80%]">VaaniDesk</p>
          <LangSwitch />
        </div>
        <div className="my-10 max-w-md md:my-0">
          <h1 className="text-[40px] font-bold leading-[1.05] md:text-[52px]">{t("loginHero")}</h1>
          <p className="mt-4 text-[17px] opacity-85">{t("loginSub")}</p>
        </div>
        <p lang="gu" className="text-[15px] opacity-80">નમસ્તે · नमस्ते · Hello</p>
      </section>

      <section className="flex items-center px-6 py-12 md:px-16">
        <div className="w-full max-w-sm">
          <p className="label-caps text-primary">{t("signIn")}</p>
          {!sent ? (
            <form onSubmit={send} className="mt-3 space-y-4">
              <h2 className="text-[30px] font-bold leading-tight">{t("byEmail")}</h2>
              <p className="text-muted-foreground">{t("noPassword")}</p>
              <div className="space-y-1.5">
                <Label htmlFor="email">{t("email")}</Label>
                <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="h-11 text-base" />
              </div>
              <Button type="submit" disabled={busy} className="h-11 w-full text-base">
                {busy ? t("sending") : <>{t("sendCode")} <ArrowRightIcon aria-hidden /></>}
              </Button>
            </form>
          ) : (
            <div className="mt-3 space-y-4">
              <h2 className="text-[30px] font-bold leading-tight">{t("checkEmail")}</h2>
              <p id="sent-to" className="text-muted-foreground">{t("sentTo").split("{email}")[0]}<span className="font-semibold text-foreground">{email}</span>{t("sentTo").split("{email}")[1]}</p>
              <InputOTP ref={codeInput} maxLength={CODE_LEN} value={code} onChange={setCode} onComplete={verify} disabled={busy} autoFocus aria-label={t("codeAria")}
                aria-invalid={error === "err_code" || undefined} aria-describedby={error ? "sent-to login-error" : "sent-to"} containerClassName="w-full">
                <InputOTPGroup className="w-full max-w-sm">
                  {Array.from({ length: CODE_LEN }, (_, i) => <InputOTPSlot key={i} index={i} aria-invalid={error === "err_code" || undefined} className="h-12 min-w-0 flex-1 text-lg" />)}
                </InputOTPGroup>
              </InputOTP>
              <div className="flex gap-3">
                <Button onClick={() => verify(code)} disabled={busy || code.length !== CODE_LEN} className="h-11 flex-1 text-base">{busy ? t("checking") : t("signIn")}</Button>
                <Button variant="outline" className="h-11" onClick={() => { setSent(false); setCode(""); }}>{t("changeEmail")}</Button>
              </div>
            </div>
          )}
          <p className="mt-8 border-t pt-4 text-sm text-muted-foreground">
            {t("justLooking")}{" "}
            <Link href="/try" className="font-medium text-foreground underline underline-offset-2">{t("tryDemo")}</Link>
          </p>
          {/* always mounted so screen readers announce the message when it appears */}
          <p id="login-error" role="alert" className="mt-4 text-sm font-medium text-destructive empty:hidden">{error && t(error)}</p>
        </div>
      </section>
    </main>
  );
}
