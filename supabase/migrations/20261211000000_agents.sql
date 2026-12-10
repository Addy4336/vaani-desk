-- M8: who owns which agent, and which phone number reaches it.
-- The Python bot reads with the service-role key (bypasses RLS); the web app reads as the signed-in user.

create table public.organisations (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(name) between 1 and 120),
  created_at timestamptz not null default now()
);

create table public.org_members (
  org_id uuid not null references public.organisations on delete cascade,
  user_id uuid not null references auth.users on delete cascade,
  role text not null default 'owner' check (role in ('owner', 'member')),
  created_at timestamptz not null default now(),
  primary key (org_id, user_id)
);
create index org_members_user_idx on public.org_members (user_id);

-- config holds one tenants.yaml entry (name, kind, services, slots, faqs, greeting, ...) without id and numbers.
create table public.agents (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organisations on delete cascade,
  slug text not null unique check (slug ~ '^[a-z0-9_]{2,40}$'),
  config jsonb not null check (jsonb_typeof(config) = 'object'),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index agents_org_idx on public.agents (org_id);

-- Digits only, no +. A number reaches exactly one agent. Only the server assigns numbers.
create table public.phone_routes (
  number text primary key check (number ~ '^[0-9]{8,15}$'),
  agent_id uuid not null references public.agents on delete cascade,
  created_at timestamptz not null default now()
);
create index phone_routes_agent_idx on public.phone_routes (agent_id);

create function public.touch_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin new.updated_at = now(); return new; end $$;
create trigger agents_touch before update on public.agents
for each row execute function public.touch_updated_at();

-- security definer so policies can check membership without recursing into org_members' own policy.
create function public.is_org_member(o uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.org_members m where m.org_id = o and m.user_id = (select auth.uid()))
$$;
revoke execute on function public.is_org_member(uuid) from public, anon;
grant execute on function public.is_org_member(uuid) to authenticated;

-- A signed-in user creates an organisation and becomes its owner in one step.
create function public.create_organisation(org_name text) returns uuid
language plpgsql security definer set search_path = '' as $$
declare new_id uuid;
begin
  if (select auth.uid()) is null then raise exception 'not signed in'; end if;
  insert into public.organisations (name) values (org_name) returning id into new_id;
  insert into public.org_members (org_id, user_id, role) values (new_id, (select auth.uid()), 'owner');
  return new_id;
end $$;
revoke execute on function public.create_organisation(text) from public, anon;
grant execute on function public.create_organisation(text) to authenticated;

alter table public.organisations enable row level security;
alter table public.org_members enable row level security;
alter table public.agents enable row level security;
alter table public.phone_routes enable row level security;

create policy "members read their organisation" on public.organisations
  for select to authenticated using (public.is_org_member(id));
create policy "members rename their organisation" on public.organisations
  for update to authenticated using (public.is_org_member(id)) with check (public.is_org_member(id));

create policy "users read their memberships" on public.org_members
  for select to authenticated using (user_id = (select auth.uid()));

create policy "members read agents" on public.agents
  for select to authenticated using (public.is_org_member(org_id));
create policy "members add agents" on public.agents
  for insert to authenticated with check (public.is_org_member(org_id));
create policy "members edit agents" on public.agents
  for update to authenticated using (public.is_org_member(org_id)) with check (public.is_org_member(org_id));
create policy "members delete agents" on public.agents
  for delete to authenticated using (public.is_org_member(org_id));

create policy "members read their numbers" on public.phone_routes
  for select to authenticated using (
    exists (select 1 from public.agents a where a.id = agent_id and public.is_org_member(a.org_id))
  );

-- Owner of the built-in demo agents (Dr Shah, Spice Route). No members: only the server edits them.
insert into public.organisations (id, name) values ('00000000-0000-0000-0000-000000000001', 'VaaniDesk demo');
