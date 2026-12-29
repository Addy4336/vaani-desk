import type { Lang } from "./agent";
import { supabase } from "./supabase";
import { locale, type UiLang } from "./i18n";

// Rows written by the voice bot (supabase/migrations/20261212000000_calls_bookings.sql); RLS limits them to the user's organisation.
export type Call = {
  id: string;
  agent_slug: string;
  channel: "browser" | "phone";
  caller_tail: string | null;
  started_at: string;
  ended_at: string | null;
  seconds: number | null;
  outcome: string | null;
  languages: Partial<Record<Lang, number>>;
  transcript: { role: "agent" | "caller"; text: string; lang?: Lang }[]; // lang: written by the bot on newer calls
};

export type Booking = { id: number; agent_slug: string; call_id: string | null; name: string; service: string; day: string; slot: string; created_at: string; test: boolean }; // test: made on a browser test call, takes no slot

const callCols = "id, agent_slug, channel, caller_tail, started_at, ended_at, seconds, outcome, languages, transcript";

export async function listCalls(agent?: string | null): Promise<Call[]> {
  let q = supabase.from("calls").select(callCols).order("started_at", { ascending: false }).limit(50);
  if (agent) q = q.eq("agent_slug", agent);
  const { data, error } = await q;
  if (error) throw error;
  return data as Call[];
}

export async function getCall(id: string): Promise<Call | null> {
  const { data, error } = await supabase.from("calls").select(callCols).eq("id", id).maybeSingle();
  if (error) throw error;
  return data as Call | null;
}

// Upcoming and past are fetched separately so a long history can never push upcoming bookings out of the limit.
// Rows come back sorted by day, slot (past first), which the bookings page relies on.
export async function listBookings(agent?: string | null): Promise<Booking[]> {
  const today = istDay(new Date());
  const cols = "id, agent_slug, call_id, name, service, day, slot, created_at, test";
  const part = (past: boolean, limit: number) => {
    let q = supabase.from("bookings").select(cols);
    if (agent) q = q.eq("agent_slug", agent);
    q = past ? q.lt("day", today).order("day", { ascending: false }).order("slot", { ascending: false }) : q.gte("day", today).order("day").order("slot");
    return q.limit(limit);
  };
  const [up, old] = await Promise.all([part(false, 200), part(true, 100)]);
  if (up.error) throw up.error;
  if (old.error) throw old.error;
  return [...(old.data as Booking[]).reverse(), ...(up.data as Booking[])];
}

const IST = "Asia/Kolkata";
// YYYY-MM-DD of a moment, in India time
export const istDay = (d: Date) => new Intl.DateTimeFormat("en-CA", { timeZone: IST }).format(d);

export function relative(iso: string, ui: UiLang = "en", now = Date.now()): string {
  const s = Math.round((new Date(iso).getTime() - now) / 1000);
  const rtf = new Intl.RelativeTimeFormat(ui, { numeric: "auto" });
  for (const [unit, n] of [["day", 86400], ["hour", 3600], ["minute", 60]] as const) if (Math.abs(s) >= n) return rtf.format(Math.round(s / n), unit);
  return ui === "gu" ? "હમણાં જ" : "just now";
}

export const stamp = (iso: string, ui: UiLang = "en") =>
  new Intl.DateTimeFormat(locale[ui], { day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZone: IST }).format(new Date(iso));

export function duration(s: number | null): string {
  if (s == null) return "—";
  const t = Math.round(Number(s));
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
}

// words: the interface's Today / Tomorrow / Yesterday; other days read "Mon, 15 Dec" in that language
export function dayLabel(day: string, today: string, ui: UiLang, words: [string, string, string]): string {
  const diff = Math.round((Date.parse(day) - Date.parse(today)) / 86400000);
  if (diff >= -1 && diff <= 1) return words[diff === 0 ? 0 : diff === 1 ? 1 : 2];
  return dateLabel(day, ui);
}
export const dateLabel = (day: string, ui: UiLang = "en") => new Intl.DateTimeFormat(locale[ui], { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(day));
