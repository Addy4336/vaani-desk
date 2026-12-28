export type Lang = "gu" | "hi" | "en";

// Mirrors the voice bot's agent config (agents.config jsonb / tenants.yaml).
export type AgentConfig = {
  id: string;
  name: string;
  name_gu?: string; // the name in Gujarati / Hindi letters, for the greetings those voices read
  name_hi?: string;
  kind: string;
  default_language: Lang;
  voice: "male" | "female";
  timezone: "Asia/Kolkata";
  hours: string;
  address: string;
  services: { name: string; spoken?: string; spoken_hi?: string; price_note?: string }[]; // spoken: said in Gujarati, spoken_hi: said in Hindi
  slots: string[];
  faqs: { q: string; a: string }[];
  greeting: { gu?: string; hi?: string; en?: string };
};

// The greetings with the old business name swapped for the new one, or null to leave them alone: an empty new name
// or a very short old one (a partial name like "H" would hit "Hello") is skipped. "$" in the name stays literal.
export function renameGreetings(greeting: AgentConfig["greeting"], from: string, to: string): AgentConfig["greeting"] | null {
  if (!to || from.length < 3 || from === to) return null;
  return Object.fromEntries(Object.entries(greeting).map(([k, v]) => [k, v?.replaceAll(from, () => to)]));
}

// Database rule: ^[a-z0-9_]{2,40}$
export function slugify(name: string): string {
  return name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 40)
    .replace(/_+$/, "");
}
