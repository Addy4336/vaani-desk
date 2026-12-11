"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowRightIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/app-shell";
import { blankConfig, templates } from "@/lib/templates";
import { slugify, type Lang } from "@/lib/agent";
import { createAgent } from "@/lib/agents-store";

const choices = [...templates.map((t) => ({ key: t.key, label: t.label, blurb: t.blurb, example: t.example as Partial<Record<Lang, string>>, config: t.config })), { key: "blank", label: "Start blank", blurb: "An empty register. Fill in every field yourself.", example: {}, config: blankConfig }];

export default function NewAgentPage() {
  const router = useRouter();
  const [pick, setPick] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const chosen = choices.find((c) => c.key === pick);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    if (!chosen) return;
    const base = slugify(name);
    if (base.length < 2) return setError("Use at least two letters or numbers in the name.");
    setBusy(true);
    // the name was checked above, so no greeting is left with a blank where the name goes
    const greeting = Object.fromEntries(Object.entries(chosen.config.greeting).map(([k, v]) => {
      const ex = chosen.example[k as Lang];
      return [k, ex ? v?.replaceAll(ex, name.trim()) : v];
    }));
    try {
      const id = await createAgent({ ...chosen.config, id: base, name: name.trim(), greeting });
      // cacheComponents keeps this page mounted but hidden after navigating; close the form so no stale name input stays in the DOM
      setPick(null); setName(""); setBusy(false);
      router.push(`/agents/${id}`);
    } catch {
      setBusy(false);
      setError("Could not save the agent. Check your connection and try again.");
    }
  }

  return (
    <>
      <PageHeader title="Build a new agent" />
      <div className="max-w-4xl px-4 py-6 md:px-10">
        <p className="mb-5 max-w-prose text-muted-foreground">Pick the kind of business closest to yours. The template fills in services, prices, slots and a greeting in Gujarati, Hindi and English; you change anything after.</p>
        <fieldset>
          <legend className="label-caps mb-2 text-primary">Template</legend>
          <div className="overflow-hidden rounded-md border bg-card">
            {choices.map((c) => (
              <label key={c.key} className={`flex cursor-pointer items-start gap-3 border-b border-hairline-soft px-4 py-3.5 last:border-0 has-[:focus-visible]:outline-2 has-[:focus-visible]:-outline-offset-2 has-[:focus-visible]:outline-ring ${pick === c.key ? "bg-muted" : "hover:bg-muted/60"}`}>
                <input type="radio" name="template" value={c.key} checked={pick === c.key} onChange={() => { setPick(c.key); setError(""); }} className="mt-1.5 size-4 accent-primary" />
                <span className="grid flex-1 gap-0.5 sm:grid-cols-[180px_1fr] sm:gap-4">
                  <span className="font-heading text-lg font-bold [font-stretch:85%]">{c.label}</span>
                  <span className="text-sm text-muted-foreground">{c.blurb}{c.example.en && <> Example: {c.example.en}.</>}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>
        {chosen && (
          <form onSubmit={create} className="mt-6 grid max-w-md gap-2">
            <Label htmlFor="bname" className="font-semibold">What is your business called?</Label>
            <Input id="bname" autoFocus value={name} onChange={(e) => { setName(e.target.value); setError(""); }} placeholder={chosen.example.en || "e.g. Mehta Eye Clinic"} aria-invalid={!!error} aria-describedby="bname-hint" />
            <p id="bname-hint" className={`text-xs ${error ? "text-destructive" : "text-muted-foreground"}`}>{error || (name ? `Web address: /agents/${slugify(name) || "…"}` : "You can change it later.")}</p>
            <p className="text-xs text-muted-foreground">The Gujarati and Hindi greetings are read by a Gujarati or Hindi voice. After creating, open step 3 Greeting and write the name there in Gujarati or Hindi letters (e.g. નેક્સ્ટેટ) so it is said right.</p>
            <Button type="submit" disabled={busy || !name.trim()} className="mt-2 w-fit">Create agent <ArrowRightIcon /></Button>
          </form>
        )}
      </div>
    </>
  );
}
