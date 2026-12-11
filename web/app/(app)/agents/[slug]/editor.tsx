"use client";

import Link from "next/link";
import { use, useEffect, useRef, useState } from "react";
import { CheckIcon, MicIcon, PlusIcon, Trash2Icon, XIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Skeleton } from "@/components/ui/skeleton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { PageHeader } from "@/components/app-shell";
import { TestCallPanel } from "@/components/test-call-panel";
import { getAgent, saveAgent } from "@/lib/agents-store";
import { demoCall } from "@/lib/demo-call";
import { useTestCall } from "@/lib/use-test-call";
import type { AgentConfig, Lang } from "@/lib/agent";

const steps = ["Business", "Services & hours", "Greeting", "Go live"] as const;

function Module({ title, action, children }: { title: string; action?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="mb-4 rounded-md border bg-card" aria-label={title}>
      <div className="flex min-h-10 items-center justify-between border-b px-4 py-2">
        <h3 className="label-caps text-primary [font-stretch:100%]">{title}</h3>
        {action}
      </div>
      {children}
    </section>
  );
}

function Field({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1">
      <Label htmlFor={id} className="text-xs font-semibold text-muted-foreground">{label}</Label>
      {children}
    </div>
  );
}


export function Editor({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const [agent, setAgent] = useState<AgentConfig | null | undefined>(undefined);
  const [step, setStep] = useState(1);
  const [saved, setSaved] = useState<"saved" | "saving" | "error">("saved");
  const { call, setCall, start, end } = useTestCall(slug);
  const [newSlot, setNewSlot] = useState("");
  const first = useRef(true);

  useEffect(() => {
    getAgent(slug).then((a) => {
      setAgent(a);
      if (a && new URLSearchParams(window.location.search).get("demo") === "1") { setCall(demoCall); setStep(2); }
    });
  }, [slug, setCall]);

  useEffect(() => {
    if (!agent) return;
    if (first.current) { first.current = false; return; }
    setSaved("saving");
    const t = setTimeout(() => saveAgent(agent).then(() => setSaved("saved"), () => setSaved("error")), 600);
    return () => clearTimeout(t);
  }, [agent]);

  if (agent === undefined) return <EditorSkeleton />;
  if (agent === null)
    return (
      <>
        <PageHeader title="Agent not found" />
        <div className="max-w-lg px-5 py-10 md:px-10">
          <p className="text-lg font-semibold">There is no agent called &ldquo;{slug}&rdquo; in this browser.</p>
          <p className="mt-1 text-muted-foreground">It may have been made in another browser, or the link has a typo.</p>
          <Button asChild className="mt-5"><Link href="/agents/new">Build a new agent</Link></Button>
        </div>
      </>
    );

  const set = (patch: Partial<AgentConfig>) => setAgent({ ...agent, ...patch });
  const setService = (i: number, patch: Partial<AgentConfig["services"][number]>) =>
    set({ services: agent.services.map((s, j) => (j === i ? { ...s, ...patch } : s)) });
  const setFaq = (i: number, patch: Partial<AgentConfig["faqs"][number]>) =>
    set({ faqs: agent.faqs.map((f, j) => (j === i ? { ...f, ...patch } : f)) });
  const addSlot = () => {
    if (/^([01]\d|2[0-3]):[0-5]\d$/.test(newSlot) && !agent.slots.includes(newSlot)) set({ slots: [...agent.slots, newSlot].sort() });
    setNewSlot("");
  };

  const panel = (
    <TestCallPanel
      {...call}
      voiceLabel={`${agent.voice === "male" ? "male" : "female"} voice`}
      onStart={() => void saveAgent(agent).then(start)}
      onEnd={() => void end()}
    />
  );

  return (
    <>
      <PageHeader title={`Set up your ${agent.kind.toLowerCase().split(" ").pop()} agent`}>
        <span className="text-xs text-muted-foreground" role="status">
          {saved === "saving" ? "Saving…" : saved === "error" ? "Not saved, will retry on next edit" : <><CheckIcon className="inline size-3.5 text-posted" aria-hidden /> Saved</>}
        </span>
      </PageHeader>
      <div className="lg:grid lg:min-h-[calc(100dvh-80px)] lg:grid-cols-[1fr_minmax(360px,440px)]">
        <div className="min-w-0 px-4 pb-28 pt-6 md:px-10 lg:border-r lg:pb-10">
          <nav aria-label="Setup steps" className="mb-6 flex w-full overflow-x-auto rounded-md border sm:w-fit">
            {steps.map((s, i) => {
              const n = i + 1, now = n === step, done = n < step;
              return (
                <button
                  key={s}
                  onClick={() => setStep(n)}
                  aria-current={now ? "step" : undefined}
                  className={`shrink-0 whitespace-nowrap border-r px-3.5 py-2 text-[13px] font-semibold last:border-r-0 focus-visible:outline-offset-[-2px] ${now ? "bg-turmeric text-turmeric-ink" : done ? "text-posted hover:bg-muted" : "text-muted-foreground hover:bg-muted"}`}
                >
                  {done ? <CheckIcon className="mr-1 inline size-3.5" aria-label="done" /> : `${n} · `}{s}
                </button>
              );
            })}
          </nav>

          {step === 1 && (
            <Module title="Business">
              <div className="grid gap-4 p-4 sm:grid-cols-2">
                <Field id="name" label="Business name"><Input id="name" value={agent.name} onChange={(e) => set({ name: e.target.value })} /></Field>
                <Field id="kind" label="Kind of business"><Input id="kind" value={agent.kind} onChange={(e) => set({ kind: e.target.value })} /></Field>
                <div className="sm:col-span-2"><Field id="address" label="Address callers are told"><Input id="address" value={agent.address} onChange={(e) => set({ address: e.target.value })} /></Field></div>
                <Field id="lang" label="First language on the call">
                  <Select value={agent.default_language} onValueChange={(v) => set({ default_language: v as Lang })}>
                    <SelectTrigger id="lang" className="w-full"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectItem value="gu">Gujarati</SelectItem><SelectItem value="hi">Hindi</SelectItem><SelectItem value="en">English</SelectItem></SelectContent>
                  </Select>
                </Field>
                <Field id="voice" label="Voice">
                  <Select value={agent.voice} onValueChange={(v) => set({ voice: v as AgentConfig["voice"] })}>
                    <SelectTrigger id="voice" className="w-full"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectItem value="female">Female</SelectItem><SelectItem value="male">Male</SelectItem></SelectContent>
                  </Select>
                </Field>
              </div>
            </Module>
          )}

          {step === 2 && (
            <>
              <Module
                title="Services offered"
                action={<Button variant="link" size="sm" className="h-auto p-0 text-foreground underline" onClick={() => set({ services: [...agent.services, { name: "" }] })}><PlusIcon /> Add service</Button>}
              >
                {agent.services.length === 0 ? (
                  <p className="px-4 py-5 text-sm text-muted-foreground">No services yet. Add what callers can book, with a price note so the agent can answer &ldquo;how much?&rdquo;.</p>
                ) : (
                  <Table className="min-w-[560px]">
                    <TableHeader>
                      <TableRow className="hover:bg-transparent">
                        <TableHead className="pl-4">Name on the list</TableHead><TableHead>Said on the call (Gujarati)</TableHead><TableHead className="w-32">Price note</TableHead><TableHead className="w-10"><span className="sr-only">Remove</span></TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {agent.services.map((s, i) => (
                        <TableRow key={i} className="border-hairline-soft">
                          <TableCell className="pl-4"><Input aria-label="Service name" value={s.name} onChange={(e) => setService(i, { name: e.target.value })} className="h-8 border-transparent bg-transparent px-1 hover:border-input focus-visible:border-input" /></TableCell>
                          <TableCell><Input lang="gu" aria-label="Spoken name" value={s.spoken ?? ""} onChange={(e) => setService(i, { spoken: e.target.value })} className="h-8 border-transparent bg-transparent px-1 hover:border-input focus-visible:border-input" /></TableCell>
                          <TableCell><Input aria-label="Price note" value={s.price_note ?? ""} onChange={(e) => setService(i, { price_note: e.target.value })} className="h-8 border-transparent bg-transparent px-1 hover:border-input focus-visible:border-input" /></TableCell>
                          <TableCell><Button variant="ghost" size="icon-sm" aria-label={`Remove ${s.name || "service"}`} onClick={() => set({ services: agent.services.filter((_, j) => j !== i) })}><Trash2Icon /></Button></TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </Module>
              <Module title="Opening hours and bookable slots">
                <div className="grid gap-4 p-4">
                  <Field id="hours" label="Opening hours, as the agent should say them"><Input id="hours" value={agent.hours} onChange={(e) => set({ hours: e.target.value })} /></Field>
                  <div className="grid gap-2">
                    <p className="text-xs font-semibold text-muted-foreground" id="slots-label">Bookable start times</p>
                    <ul className="flex flex-wrap gap-2" aria-labelledby="slots-label">
                      {agent.slots.map((t) => (
                        <li key={t} className="flex items-center gap-1 rounded-sm border bg-background py-0.5 pl-2 pr-0.5 font-heading text-sm font-semibold">
                          {t}
                          <Button variant="ghost" size="icon-xs" aria-label={`Remove ${t}`} onClick={() => set({ slots: agent.slots.filter((x) => x !== t) })}><XIcon /></Button>
                        </li>
                      ))}
                      <li className="flex items-center gap-1">
                        <Input aria-label="New slot, HH:MM" type="time" value={newSlot} onChange={(e) => setNewSlot(e.target.value)} onKeyDown={(e) => e.key === "Enter" && addSlot()} className="h-7 w-28" />
                        <Button variant="outline" size="sm" onClick={addSlot}>Add</Button>
                      </li>
                    </ul>
                  </div>
                </div>
              </Module>
              <Module title="Questions callers ask" action={<Button variant="link" size="sm" className="h-auto p-0 text-foreground underline" onClick={() => set({ faqs: [...agent.faqs, { q: "", a: "" }] })}><PlusIcon /> Add question</Button>}>
                {agent.faqs.length === 0 && <p className="px-4 py-5 text-sm text-muted-foreground">No questions yet. Add the ones your front desk hears every day.</p>}
                {agent.faqs.map((f, i) => (
                  <div key={i} className="grid gap-2 border-b border-hairline-soft p-4 last:border-0 sm:grid-cols-[1fr_1.4fr_auto]">
                    <Input aria-label="Question" value={f.q} onChange={(e) => setFaq(i, { q: e.target.value })} />
                    <Input aria-label="Answer" value={f.a} onChange={(e) => setFaq(i, { a: e.target.value })} />
                    <Button variant="ghost" size="icon" aria-label="Remove question" onClick={() => set({ faqs: agent.faqs.filter((_, j) => j !== i) })}><Trash2Icon /></Button>
                  </div>
                ))}
              </Module>
            </>
          )}

          {step === 3 && (
            <Module title="Greeting">
              <div className="grid gap-4 p-4">
                {(["gu", "hi", "en"] as const).map((l) => (
                  <Field key={l} id={`greet-${l}`} label={`${{ gu: "Gujarati", hi: "Hindi", en: "English" }[l]}${l === agent.default_language ? " (first language)" : ""}`}>
                    <Textarea id={`greet-${l}`} lang={l} rows={2} className="text-base leading-relaxed" value={agent.greeting[l] ?? ""} onChange={(e) => set({ greeting: { ...agent.greeting, [l]: e.target.value } })} />
                  </Field>
                ))}
              </div>
            </Module>
          )}

          {step === 4 && (
            <Module title="Go live">
              <div className="grid divide-y divide-hairline-soft">
                <div className="p-4">
                  <p className="font-semibold">Browser test call · free, ready now</p>
                  <p className="mt-1 text-sm text-muted-foreground">Talk to your agent from this page with your laptop or phone microphone. Nothing is charged and no real customer hears it.</p>
                </div>
                <div className="p-4">
                  <p className="font-semibold">Phone number · coming in M12</p>
                  <p className="mt-1 text-sm text-muted-foreground">A real Indian number that rings this agent. The free plan will include 3 calls of up to 3 minutes on a shared demo number. Not available yet.</p>
                </div>
              </div>
            </Module>
          )}

          <div className="flex justify-between">
            <Button variant="outline" disabled={step === 1} onClick={() => setStep(step - 1)}>Back</Button>
            {step < 4 && <Button onClick={() => setStep(step + 1)}>Next: {steps[step]}</Button>}
          </div>
        </div>

        <aside id="test-call" className="sticky top-0 hidden h-[calc(100dvh-80px)] bg-side px-8 py-7 lg:block">{panel}</aside>
      </div>

      <div className="fixed inset-x-0 bottom-0 z-20 border-t bg-background/95 p-3 lg:hidden">
        <Sheet>
          <SheetTrigger asChild>
            <Button size="lg" className="h-12 w-full font-heading text-base font-bold">
              {call.state === "live" ? <span aria-hidden className="size-2.5 rounded-full bg-turmeric" /> : <MicIcon />}
              {call.state === "live" ? "Return to live call" : "Talk to your agent"}
            </Button>
          </SheetTrigger>
          <SheetContent side="bottom" className="h-[88dvh] rounded-t-md bg-side px-4 pb-4 pt-10">
            <SheetTitle className="sr-only">Test call</SheetTitle>
            {panel}
          </SheetContent>
        </Sheet>
      </div>
    </>
  );
}

export function EditorSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading agent">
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
