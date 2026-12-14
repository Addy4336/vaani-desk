-- Abuse limits for open sign-up: the bot re-reads every agent config every 10 s, so one huge config or hundreds of agents would slow every call.

alter table public.agents drop constraint if exists agents_config_size;
alter table public.agents add constraint agents_config_size check (pg_column_size(config) < 20000);

create or replace function public.limit_agents_per_org() returns trigger
language plpgsql set search_path = '' as $$
begin
  perform pg_advisory_xact_lock(hashtextextended(new.org_id::text, 0));
  if (select count(*) from public.agents where org_id = new.org_id and id <> new.id) >= 10 then
    raise exception 'agent limit reached (10 per organisation)' using errcode = '53400';
  end if;
  return new;
end $$;

drop trigger if exists agents_limit_per_org on public.agents;
create trigger agents_limit_per_org before insert on public.agents
  for each row execute function public.limit_agents_per_org();
