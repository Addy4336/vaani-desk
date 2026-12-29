-- One organisation per user, so the 10-agent limit cannot be passed by creating more organisations.
-- Asking again returns the one the user already has, which also covers two tabs on a first sign-in.

create or replace function public.create_organisation(org_name text) returns uuid
language plpgsql security definer set search_path = '' as $$
declare new_id uuid;
begin
  if (select auth.uid()) is null then raise exception 'not signed in'; end if;
  perform pg_advisory_xact_lock(hashtextextended((select auth.uid())::text, 0));
  select org_id into new_id from public.org_members where user_id = (select auth.uid()) order by created_at limit 1;
  if new_id is not null then return new_id; end if;
  insert into public.organisations (name) values (org_name) returning id into new_id;
  insert into public.org_members (org_id, user_id, role) values (new_id, (select auth.uid()), 'owner');
  return new_id;
end $$;
