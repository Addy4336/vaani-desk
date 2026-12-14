-- M11: call history and bookings, written by the bot with the service key, read by organisation members.
-- Bookings live only here (one row per slot, so two calls can never take the same slot).

create table public.calls (
  id text primary key,
  agent_slug text not null references public.agents (slug) on update cascade on delete cascade,
  channel text not null check (channel in ('browser', 'phone')),
  caller_tail text,                       -- last digits only; full numbers are never stored
  started_at timestamptz not null,
  ended_at timestamptz,
  seconds numeric,
  outcome text,
  languages jsonb not null default '{}',  -- turns per language, e.g. {"gu": 4, "hi": 1}
  transcript jsonb not null default '[]'  -- [{"role": "agent"|"caller", "text": "..."}]
);
create index calls_agent_started on public.calls (agent_slug, started_at desc);

create table public.bookings (
  id bigint generated always as identity primary key,
  agent_slug text not null references public.agents (slug) on update cascade on delete cascade,
  call_id text references public.calls (id) on delete set null,
  name text not null,
  service text not null,
  day date not null,
  slot text not null,
  created_at timestamptz not null default now(),
  unique (agent_slug, day, slot)
);

alter table public.calls enable row level security;
alter table public.bookings enable row level security;

create policy "members read their calls" on public.calls for select to authenticated
  using (exists (select 1 from public.agents a where a.slug = agent_slug and public.is_org_member(a.org_id)));
create policy "members read their bookings" on public.bookings for select to authenticated
  using (exists (select 1 from public.agents a where a.slug = agent_slug and public.is_org_member(a.org_id)));
