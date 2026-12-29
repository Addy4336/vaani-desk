-- Bookings made on a browser test call are kept and labelled, but never take a slot: anyone can open a browser call.
-- Apply BEFORE running the bot or the web app that reads this column.

alter table public.bookings add column if not exists test boolean not null default false;
alter table public.bookings drop constraint if exists bookings_agent_slug_day_slot_key;
create unique index if not exists bookings_one_per_slot on public.bookings (agent_slug, day, slot) where not test;
