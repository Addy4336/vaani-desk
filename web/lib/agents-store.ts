import type { AgentConfig } from "./agent";
import { supabase } from "./supabase";

// agents.slug is the agent's id everywhere (the bot answers as tenant <slug>); the rest of AgentConfig is agents.config.
type Row = { slug: string; config: Omit<AgentConfig, "id"> };
const toAgent = (r: Row): AgentConfig => ({ ...r.config, id: r.slug });
const toConfig = ({ id: _id, ...config }: AgentConfig) => config; // eslint-disable-line @typescript-eslint/no-unused-vars

export async function listAgents(): Promise<AgentConfig[]> {
  const { data, error } = await supabase.from("agents").select("slug, config").order("updated_at", { ascending: false });
  if (error) throw error;
  return (data as Row[]).map(toAgent);
}

export async function getAgent(slug: string): Promise<AgentConfig | null> {
  const { data, error } = await supabase.from("agents").select("slug, config").eq("slug", slug).maybeSingle();
  if (error) throw error;
  return data ? toAgent(data as Row) : null;
}

export async function saveAgent(agent: AgentConfig): Promise<void> {
  const { error } = await supabase.from("agents").update({ config: toConfig(agent) }).eq("slug", agent.id);
  if (error) throw error;
}

// The user's organisation; the first sign-in creates one named after their email.
async function orgId(): Promise<string> {
  const { data, error } = await supabase.from("org_members").select("org_id").limit(1).maybeSingle();
  if (error) throw error;
  if (data) return data.org_id;
  const { data: user } = await supabase.auth.getUser();
  const { data: id, error: e2 } = await supabase.rpc("create_organisation", { org_name: user.user?.email ?? "My business" });
  if (e2) throw e2;
  return id as string;
}

// Slugs are unique across all businesses, so a taken one gets a numbered suffix. Returns the slug actually used.
export async function createAgent(agent: AgentConfig): Promise<string> {
  const org = await orgId();
  for (let n = 1; n < 20; n++) {
    const slug = n === 1 ? agent.id : `${agent.id.slice(0, 36)}_${n}`;
    const { error } = await supabase.from("agents").insert({ org_id: org, slug, config: toConfig(agent) });
    if (!error) return slug;
    if (error.code !== "23505") throw error; // anything but "slug taken"
  }
  throw new Error("no free slug");
}
