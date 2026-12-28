"use client";

import Link from "next/link";
import { use, useEffect, useRef, useState } from "react";
import { CheckIcon, ChevronDownIcon, MicIcon, PlusIcon, SquareIcon, Trash2Icon, Volume2Icon, XIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Skeleton } from "@/components/ui/skeleton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { PageHeader } from "@/components/app-shell";
import { Notice } from "@/components/notice";
import { TestCallPanel } from "@/components/test-call-panel";
import { getAgent, saveAgent } from "@/lib/agents-store";
import { demoCall } from "@/lib/demo-call";
import { offerError, type CallError } from "@/lib/call-errors";
import { useBotStatus, useTestCall } from "@/lib/use-test-call";
import { renameGreetings, type AgentConfig, type Lang } from "@/lib/agent";
import { useT, type Key } from "@/lib/i18n";

// a refused voice preview: rate/daily/busy/offline/network reuse the test-call messages; anything else is a plain "preview unavailable"
const PREVIEW_ERR: Record<CallError, Key> = { rate: "ce_rate", daily: "ce_daily", busy: "ce_busy", offline: "ce_offline", network: "ce_network", mic: "previewErr", start: "previewErr", captcha: "previewErr" };

const steps = ["step1", "step2", "step3", "step4"] as const;
// Service cells wrap long names (textareas) but stay one line of data: Enter does not add a line break.
const cell = "min-h-8 resize-none px-1 py-1 sm:border-transparent sm:bg-transparent sm:hover:border-input sm:focus-visible:border-input";
const cellLabel = "text-xs font-semibold text-muted-foreground sm:hidden";
const noEnter = (e: React.KeyboardEvent) => { if (e.key === "Enter") e.preventDefault(); };

// With onToggle the title becomes a disclosure button and children show only when open.
function Module({ title, action, children, open = true, onToggle }: { title: string; action?: React.ReactNode; children: React.ReactNode; open?: boolean; onToggle?(): void }) {
  return (
    <section className="mb-4 rounded-md border bg-card" aria-label={title}>
      <div className={`flex min-h-10 items-center justify-between px-4 py-2 ${open ? "border-b" : ""}`}>
        <h3 tabIndex={-1} className="label-caps text-primary [font-stretch:100%]">
          {onToggle ? (
            <button type="button" aria-expanded={open} onClick={onToggle} className="flex items-center gap-1 rounded-sm uppercase">
              <ChevronDownIcon aria-hidden className={`size-4 transition-transform ${open ? "" : "-rotate-90"}`} />{title}
            </button>
          ) : title}
        </h3>
        {action}
      </div>
      {open && children}
    </section>
  );
}

function Field({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div className="grid content-start gap-1">
      <Label htmlFor={id} className="text-xs font-semibold text-muted-foreground">{label}</Label>
      {children}
    </div>
  );
}


function stopPreviewOf(a: HTMLAudioElement | null) {
  a?.pause();
  if (a?.src.startsWith("blob:")) URL.revokeObjectURL(a.src);
}

export function Editor({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const [agent, setAgent] = useState<AgentConfig | null | undefined | "error">(undefined);
  const [retry, setRetry] = useState(0);
  const [step, setStep] = useState(1);
  const stepBody = useRef<HTMLDivElement>(null);
  const firstStep = useRef(true);
  const [saved, setSaved] = useState<"idle" | "saved" | "saving" | "error">("idle");
  const { call, setCall, start, end, tapToHear } = useTestCall(slug);
  const { bot, recheck } = useBotStatus();
  const [newSlot, setNewSlot] = useState("");
  const dirty = useRef(false); // only a real edit saves (and shows Saved)
  const named = useRef(""); // last non-empty business name, the one written in the greetings
  const namedLocal = useRef({ gu: "", hi: "" }); // same for the Gujarati / Hindi letters names
  const [faqOpen, setFaqOpen] = useState(false);
  const previewAudio = useRef<HTMLAudioElement | null>(null);
  const [preview, setPreview] = useState<{ lang: Lang; status: "loading" | "playing" | "error"; err?: CallError } | null>(null);
  const { t } = useT();

  function stopPreview() {
    stopPreviewOf(previewAudio.current);
    previewAudio.current = null;
  }

  useEffect(() => {
    getAgent(slug).then((a) => {
      setAgent(a);
      named.current = a?.name.trim() ?? "";
      namedLocal.current = { gu: a?.name_gu?.trim() ?? "", hi: a?.name_hi?.trim() ?? "" };
      if (a && new URLSearchParams(window.location.search).get("demo") === "1") { setCall(demoCall); setStep(2); }
    }, () => setAgent("error"));
  }, [slug, setCall, retry]);

  // a new step replaces the form: move focus to its heading so keyboard and screen-reader users land on it
  useEffect(() => {
    if (firstStep.current) { firstStep.current = false; return; }
    stepBody.current?.querySelector<HTMLElement>("h3")?.focus();
  }, [step]);

  useEffect(() => {
    if (!agent || agent === "error" || !dirty.current) return;
    setSaved("saving");
    const t = setTimeout(() => saveAgent(agent).then(() => setSaved("saved"), () => setSaved("error")), 600);
    return () => clearTimeout(t);
  }, [agent]);

  useEffect(() => () => stopPreviewOf(previewAudio.current), []);

  if (agent === undefined) return <EditorSkeleton />;
  if (agent === "error")
    return (
      <>
        <PageHeader title={t("navSetup")} />
        <div className="max-w-lg md:px-6">
          <Notice alert title={t("agentLoadErr")} body={t("checkNet")}>
            <Button variant="outline" className="mt-4" onClick={() => { setAgent(undefined); setRetry(retry + 1); }}>{t("retry")}</Button>
          </Notice>
        </div>
      </>
    );
  if (agent === null)
    return (
      <>
        <PageHeader title={t("notFound")} />
        <div className="max-w-lg px-5 py-10 md:px-10">
          <p className="text-lg font-semibold">{t("notFoundBody", { slug })}</p>
          <p className="mt-1 text-muted-foreground">{t("notFoundHint")}</p>
          <Button asChild className="mt-5"><Link href="/agents/new">{t("newTitle")}</Link></Button>
        </div>
      </>
    );

  const set = (patch: Partial<AgentConfig>) => { dirty.current = true; setAgent({ ...agent, ...patch }); };
  // Rewrite the old name in every greeting once the name field loses focus: doing it per keystroke would replace
  // partial names like "H" inside other words ("Hello"). An emptied or very short old name leaves the greetings alone.
  const renameOnBlur = () => {
    const to = agent.name.trim(), greeting = renameGreetings(agent.greeting, named.current, to);
    if (!greeting) return;
    named.current = to;
    set({ greeting });
  };
  // Same for the Gujarati / Hindi letters name, in that language's greeting only; the first time it replaces the English name.
  const renameLocal = (l: "gu" | "hi") => {
    const to = (l === "gu" ? agent.name_gu : agent.name_hi)?.trim() ?? "";
    const from = namedLocal.current[l] || named.current;
    if (!to || !from || from === to) return;
    namedLocal.current[l] = to;
    set({ greeting: { ...agent.greeting, [l]: agent.greeting[l]?.replaceAll(from, () => to) } });
  };
  async function hear(l: Lang) {
    const playing = preview?.lang === l && preview.status !== "error";
    stopPreview();
    if (playing) return setPreview(null); // second press stops it
    const me = new Audio();
    previewAudio.current = me;
    setPreview({ lang: l, status: "loading" });
    try {
      const r = await fetch("/bot/api/say", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: (agent as AgentConfig).greeting[l] ?? "", lang: l, voice: (agent as AgentConfig).voice }),
      });
      if (!r.ok) {
        throw offerError(r.status, await r.json().then((j: { reason?: string; detail?: string }) => j.reason ?? j.detail, () => ""));
      }
      const url = URL.createObjectURL(await r.blob());
      if (previewAudio.current !== me) return URL.revokeObjectURL(url); // another preview started meanwhile
      me.src = url;
      me.onended = () => { stopPreview(); setPreview(null); };
      setPreview({ lang: l, status: "playing" });
      await me.play();
    } catch (e) {
      if (previewAudio.current === me) setPreview({ lang: l, status: "error", err: typeof e === "string" ? (e as CallError) : "network" });
    }
  }
  // the spoken name is edited in the agent's language; an English agent says the listed name, so its field stays the Gujarati one
  const spokenLang = agent.default_language === "hi" ? "hi" : "gu";
  const spokenKey = spokenLang === "hi" ? "spoken_hi" : "spoken";
  const setService = (i: number, patch: Partial<AgentConfig["services"][number]>) =>
    set({ services: agent.services.map((s, j) => (j === i ? { ...s, ...patch } : s)) });
  const setFaq = (i: number, patch: Partial<AgentConfig["faqs"][number]>) =>
    set({ faqs: agent.faqs.map((f, j) => (j === i ? { ...f, ...patch } : f)) });
  const addSlot = () => {
    if (/^([01]\d|2[0-3]):[0-5]\d$/.test(newSlot) && !agent.slots.includes(newSlot)) set({ slots: [...agent.slots, newSlot].sort() });
    setNewSlot("");
  };

  const startCall = () => void saveAgent(agent).then(start);
  const panel = (
    <TestCallPanel
      {...call}
      voiceLabel={agent.voice === "male" ? t("maleVoice") : t("femaleVoice")}
      onStart={startCall}
      onEnd={() => void end()}
      onTapToHear={() => void tapToHear()}
      bot={bot}
      onRecheck={recheck}
    />
  );

  return (
    <>
      <PageHeader title={t("setupTitle", { kind: agent.kind.toLowerCase().split(" ").pop() ?? "" })}>
        <span role="status" className={saved === "idle" ? "sr-only" : `inline-flex items-center gap-1 rounded-sm border px-2 py-0.5 text-[13px] font-semibold ${saved === "error" ? "border-destructive text-destructive" : saved === "saved" ? "border-posted text-posted" : "text-muted-foreground"}`}>
          {saved === "saving" ? t("saving") : saved === "error" ? t("notSaved") : saved === "saved" && <><CheckIcon className="size-3.5" aria-hidden /> {t("saved")}</>}
        </span>
      </PageHeader>
      <div className="lg:grid lg:min-h-[calc(100dvh-80px)] lg:grid-cols-[1fr_minmax(360px,440px)]">
        <div ref={stepBody} className="min-w-0 px-4 pb-28 pt-6 md:px-10 lg:border-r lg:pb-10">
          <nav aria-label={t("setupSteps")} className="mb-6 grid grid-cols-2 gap-px overflow-hidden rounded-md border bg-border sm:flex sm:w-fit">
            {steps.map((s, i) => {
              const n = i + 1, now = n === step, done = n < step;
              return (
                <button
                  key={s}
                  type="button"
                  onClick={() => setStep(n)}
                  aria-current={now ? "step" : undefined}
                  className={`min-h-10 px-3 py-2 text-left text-[13px] font-semibold focus-visible:outline-offset-[-2px] sm:whitespace-nowrap sm:px-3.5 ${now ? "bg-turmeric text-turmeric-ink" : done ? "bg-background text-posted hover:bg-muted" : "bg-background text-muted-foreground hover:bg-muted"}`}
                >
                  {done ? <CheckIcon className="mr-1 inline size-3.5" aria-label={t("done")} /> : `${n} · `}{t(s)}
                </button>
              );
            })}
          </nav>

          {step === 1 && (
            <Module title={t("step1")}>
              <div className="grid gap-4 p-4 sm:grid-cols-2">
                <Field id="name" label={t("businessName")}>
                  <Input id="name" value={agent.name} onChange={(e) => set({ name: e.target.value })} onBlur={renameOnBlur}aria-describedby="name-hint" />
                  <p id="name-hint" className="text-xs text-muted-foreground">{t("nameHint")}</p>
                </Field>
                <Field id="kind" label={t("kind")}><Input id="kind" value={agent.kind} onChange={(e) => set({ kind: e.target.value })} /></Field>
                <Field id="name-gu" label={t("nameGu")}>
                  <Input id="name-gu" lang="gu" value={agent.name_gu ?? ""} placeholder={`${t("eg")} શાહ ડેન્ટલ ક્લિનિક`} onChange={(e) => set({ name_gu: e.target.value })} onBlur={() => renameLocal("gu")} />
                </Field>
                <Field id="name-hi" label={t("nameHi")}>
                  <Input id="name-hi" lang="hi" value={agent.name_hi ?? ""} placeholder={`${t("eg")} शाह डेंटल क्लिनिक`} onChange={(e) => set({ name_hi: e.target.value })} onBlur={() => renameLocal("hi")} />
                </Field>
                <div className="sm:col-span-2"><Field id="address" label={t("address")}><Input id="address" value={agent.address} placeholder={t("addressPh")} onChange={(e) => set({ address: e.target.value })} /></Field></div>
                <Field id="lang" label={t("firstLang")}>
                  <Select value={agent.default_language} onValueChange={(v) => set({ default_language: v as Lang })}>
                    <SelectTrigger id="lang" className="w-full"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectItem value="gu">{t("gu")}</SelectItem><SelectItem value="hi">{t("hi")}</SelectItem><SelectItem value="en">{t("en")}</SelectItem></SelectContent>
                  </Select>
                </Field>
                <Field id="voice" label={t("voice")}>
                  <Select value={agent.voice} onValueChange={(v) => set({ voice: v as AgentConfig["voice"] })}>
                    <SelectTrigger id="voice" className="w-full"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectItem value="female">{t("female")}</SelectItem><SelectItem value="male">{t("male")}</SelectItem></SelectContent>
                  </Select>
                </Field>
              </div>
            </Module>
          )}

          {step === 2 && (
            <>
              <Module
                title={t("services")}
                action={<Button variant="link" size="sm" className="h-auto p-0 text-foreground underline" onClick={() => set({ services: [...agent.services, { name: "" }] })}><PlusIcon /> {t("addService")}</Button>}
              >
                {agent.services.length === 0 ? (
                  <p className="px-4 py-5 text-sm text-muted-foreground">{t("noServices")}</p>
                ) : (
                  <div role="list" aria-label={t("servicesList")}>
                    <div aria-hidden className="hidden grid-cols-[1.4fr_1fr_8rem_2.5rem] gap-2 border-b px-4 py-2 text-xs font-semibold text-muted-foreground sm:grid">
                      <span>{t("colName")}</span><span>{t("colSpoken", { lang: t(spokenLang) })}</span><span>{t("colPrice")}</span><span />
                    </div>
                    {agent.services.map((s, i) => (
                      <div role="listitem" key={i} className="grid grid-cols-[1fr_auto] gap-2 border-b border-hairline-soft px-4 py-3 last:border-0 sm:grid-cols-[1.4fr_1fr_8rem_2.5rem] sm:py-1.5">
                        <label className="grid gap-1 sm:contents"><span className={cellLabel}>{t("service")}</span><Textarea rows={1} aria-label={t("serviceName")} placeholder={t("colName")} value={s.name} onChange={(e) => setService(i, { name: e.target.value })} onKeyDown={noEnter} className={cell} /></label>
                        <Button variant="ghost" size="icon-sm" className="self-end sm:order-last sm:self-auto" aria-label={t("remove", { x: s.name || t("service") })} onClick={() => set({ services: agent.services.filter((_, j) => j !== i) })}><Trash2Icon /></Button>
                        <label className="col-span-2 grid gap-1 sm:contents"><span className={cellLabel}>{t("spokenName", { lang: t(spokenLang) })}</span><Textarea rows={1} lang={spokenLang} aria-label={t("spokenNameAria", { lang: t(spokenLang) })} placeholder={t("colSpoken", { lang: t(spokenLang) })} value={s[spokenKey] ?? ""} onChange={(e) => setService(i, { [spokenKey]: e.target.value })} onKeyDown={noEnter} className={cell} /></label>
                        <label className="col-span-2 grid gap-1 sm:contents"><span className={cellLabel}>{t("price")}</span><Input aria-label={t("colPrice")} placeholder={t("colPrice")} value={s.price_note ?? ""} onChange={(e) => setService(i, { price_note: e.target.value })} className="h-8 px-1 sm:border-transparent sm:bg-transparent sm:hover:border-input sm:focus-visible:border-input" /></label>
                      </div>
                    ))}
                  </div>
                )}
              </Module>
              <Module title={t("hoursModule")}>
                <div className="grid gap-4 p-4">
                  <Field id="hours" label={t("hours")}><Input id="hours" value={agent.hours} onChange={(e) => set({ hours: e.target.value })} /></Field>
                  <div className="grid gap-2">
                    <p className="text-xs font-semibold text-muted-foreground" id="slots-label">{t("slots")}</p>
                    <ul className="flex flex-wrap gap-2" aria-labelledby="slots-label">
                      {agent.slots.map((slot) => (
                        <li key={slot} className="flex items-center gap-1 rounded-sm border bg-background py-0.5 pl-2 pr-0.5 font-heading text-sm font-semibold">
                          {slot}
                          <Button variant="ghost" size="icon-xs" className="max-sm:size-10" aria-label={t("remove", { x: slot })} onClick={() => set({ slots: agent.slots.filter((x) => x !== slot) })}><XIcon /></Button>
                        </li>
                      ))}
                      <li className="flex items-center gap-1">
                        <Input aria-label={t("newSlot")} type="time" value={newSlot} onChange={(e) => setNewSlot(e.target.value)} onKeyDown={(e) => e.key === "Enter" && addSlot()} className="h-7 w-28 max-sm:h-10" />
                        <Button variant="outline" size="sm" className="max-sm:h-10" onClick={addSlot}>{t("add")}</Button>
                      </li>
                    </ul>
                  </div>
                </div>
              </Module>
              <Module
                title={t("faqs", { n: agent.faqs.length })}
                open={faqOpen || agent.faqs.length === 0}
                onToggle={() => setFaqOpen(!faqOpen)}
                action={<Button variant="link" size="sm" className="h-auto p-0 text-foreground underline" onClick={() => { set({ faqs: [...agent.faqs, { q: "", a: "" }] }); setFaqOpen(true); }}><PlusIcon /> {t("addQ")}</Button>}
              >
                {agent.faqs.length === 0 && <p className="px-4 py-5 text-sm text-muted-foreground">{t("noFaqs")}</p>}
                {agent.faqs.map((f, i) => (
                  <div key={i} className="grid gap-2 border-b border-hairline-soft p-4 last:border-0 sm:grid-cols-[1fr_1.4fr_auto]">
                    <Textarea rows={1} aria-label={t("question")} value={f.q} onChange={(e) => setFaq(i, { q: e.target.value })} onKeyDown={noEnter} className="min-h-9 resize-none" />
                    <Textarea rows={1} aria-label={t("answer")} value={f.a} onChange={(e) => setFaq(i, { a: e.target.value })} className="min-h-9 resize-none" />
                    <Button variant="ghost" size="icon" aria-label={t("removeQ")} onClick={() => set({ faqs: agent.faqs.filter((_, j) => j !== i) })}><Trash2Icon /></Button>
                  </div>
                ))}
              </Module>
            </>
          )}

          {step === 3 && (
            <Module title={t("step3")}>
              <div className="grid gap-4 p-4">
                {(["gu", "hi", "en"] as const).map((l) => (
                  <Field key={l} id={`greet-${l}`} label={`${t(l)}${l === agent.default_language ? t("firstLangNote") : ""}`}>
                    <Textarea id={`greet-${l}`} lang={l} rows={2} className="text-base leading-relaxed" value={agent.greeting[l] ?? ""} onChange={(e) => set({ greeting: { ...agent.greeting, [l]: e.target.value } })} />
                    <div className="flex items-center gap-2">
                      <Button variant="outline" size="sm" className="max-sm:h-10" disabled={!agent.greeting[l]?.trim()} aria-busy={preview?.lang === l && preview.status === "loading"} onClick={() => void hear(l)}>
                        {preview?.lang === l && preview.status === "playing" ? <><SquareIcon /> {t("stop")}</>
                          : preview?.lang === l && preview.status === "loading" ? <><span aria-hidden className="size-3.5 animate-spin rounded-full border-2 border-current/30 border-t-current" /> {t("loading")}</>
                          : <><Volume2Icon /> {t("hear")}</>}
                      </Button>
                      {preview?.lang === l && preview.status === "error" && <span role="status" className="text-xs text-muted-foreground">{t(PREVIEW_ERR[preview.err ?? "start"])}</span>}
                    </div>
                    {l !== "en" && !(l === "gu" ? agent.name_gu : agent.name_hi)?.trim() && /[A-Za-z]/.test(agent.name) && agent.name.trim() && agent.greeting[l]?.includes(agent.name.trim()) && (
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-sm border-l-4 border-turmeric bg-muted px-3 py-2 text-sm">
                        <span>{t("nudge")}</span>
                        <Button variant="link" className="h-10 p-0 text-foreground underline sm:h-auto" onClick={() => { setStep(1); setTimeout(() => document.getElementById(`name-${l}`)?.focus()); }}>{t("nudgeBtn", { lang: t(l) })}</Button>
                      </div>
                    )}
                  </Field>
                ))}
              </div>
            </Module>
          )}

          {step === 4 && (
            <Module title={t("step4")}>
              <div className="grid divide-y divide-hairline-soft">
                <div className="p-4">
                  <p className="font-semibold">{t("browserTestTitle")}</p>
                  <p className="mt-1 text-sm text-muted-foreground">{t("browserTestBody")}</p>
                  <p className="mt-3 hidden text-sm font-semibold lg:block">{t("usePanel")}</p>
                  <Button className="mt-3 lg:hidden" onClick={startCall} disabled={call.state === "live" || call.state === "connecting"}><MicIcon /> {call.state === "live" ? t("onCallSee") : t("startTest")}</Button>
                </div>
                <div className="p-4">
                  <p className="font-semibold">{t("phoneTitle")}</p>
                  <p className="mt-1 text-sm text-muted-foreground">{t("phoneBody")}</p>
                </div>
              </div>
            </Module>
          )}

          <div className="flex justify-between">
            <Button variant="outline" disabled={step === 1} onClick={() => setStep(step - 1)}>{t("back")}</Button>
            {step < 4 && <Button onClick={() => setStep(step + 1)}>{t("next", { step: t(steps[step]) })}</Button>}
          </div>
        </div>

        <aside id="test-call" className="sticky top-0 hidden h-[calc(100dvh-80px)] bg-side px-8 py-7 lg:block">{panel}</aside>
      </div>

      <div className="fixed inset-x-0 bottom-0 z-20 border-t bg-background/95 p-3 md:left-[248px] lg:hidden">
        <Sheet>
          <SheetTrigger asChild>
            <Button size="lg" className="h-12 w-full font-heading text-base font-bold">
              {call.state === "live" ? <span aria-hidden className="size-2.5 rounded-full bg-turmeric" /> : <MicIcon />}
              {call.state === "live" ? t("returnCall") : t("talk")}
            </Button>
          </SheetTrigger>
          <SheetContent side="bottom" className="h-[88dvh] rounded-t-md bg-side px-4 pb-4 pt-10">
            <SheetTitle className="sr-only">{t("navTest")}</SheetTitle>
            {panel}
          </SheetContent>
        </Sheet>
      </div>
    </>
  );
}

export function EditorSkeleton() {
  const { t } = useT();
  return (
    <div aria-busy="true" aria-label={t("loadingAgent")}>
      <div className="border-b px-5 pb-4 pt-6 md:px-10"><Skeleton className="h-8 w-64 bg-muted" /></div>
      <div className="lg:grid lg:grid-cols-[1fr_minmax(360px,440px)]">
        <div className="px-4 pt-6 md:px-10">
          <Skeleton className="mb-6 h-9 w-full max-w-md bg-muted" />
          {[0, 1].map((k) => (
            <div key={k} className="mb-4 rounded-md border bg-card">
              <div className="border-b px-4 py-3"><Skeleton className="h-3 w-28 bg-muted" /></div>
              {[0, 1, 2].map((r) => <div key={r} className="border-b border-hairline-soft px-4 py-3 last:border-0"><Skeleton className="h-4 w-3/4 bg-muted" /></div>)}
            </div>
          ))}
        </div>
        <div className="hidden h-96 bg-side lg:block" />
      </div>
    </div>
  );
}
