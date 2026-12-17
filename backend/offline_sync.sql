-- offline_sync.sql
-- ─────────────────────────────────────────────────────────────
-- What the offline phone app needs (see docs/superpowers/specs/
-- 2026-12-17-offline-phone-design.md). Applied by the desktop at
-- every start (database.py); safe to re-run.
--   * client_id: the phone's id for a row it made offline, so a
--     retried insert can't create a duplicate.
--   * applied_ops + *_once functions: each phone change that earns
--     points is applied at most once, even if it is sent twice.
-- No question marks in this file: the desktop's adapter rewrites them.
-- ─────────────────────────────────────────────────────────────

alter table if exists public.tasks          add column if not exists client_id text unique;
alter table if exists public.planner_items  add column if not exists client_id text unique;
alter table if exists public.diary_entries  add column if not exists client_id text unique;
alter table if exists public.thoughts       add column if not exists client_id text unique;
alter table if exists public.money_log      add column if not exists client_id text unique;
alter table if exists public.book_pages_log add column if not exists client_id text unique;
alter table if exists public.work_log       add column if not exists client_id text unique;

create table if not exists public.applied_ops (
  op_id      text primary key,
  applied_at timestamptz not null default now()
);
alter table public.applied_ops enable row level security;
-- owner-only like every table; on a brand-new database supabase_security.sql
-- (run after the tables exist) adds this policy instead
do $$ begin
  if exists (select from pg_proc where proname = 'is_owner') then
    drop policy if exists owner_only on public.applied_ops;
    create policy owner_only on public.applied_ops for all to authenticated
      using (public.is_owner()) with check (public.is_owner());
  end if;
end $$;
revoke all on public.applied_ops from anon;
grant select, insert on public.applied_ops to authenticated;

-- True the first time an op id is seen, false on every repeat.
create or replace function public.op_once(p_op_id text) returns boolean
language plpgsql as $$
begin
  insert into public.applied_ops (op_id) values (p_op_id) on conflict do nothing;
  return found;
end $$;

create or replace function public.award_points_once(p_op_id text, p_amount integer, p_day text)
returns boolean language plpgsql as $$
begin
  if not public.op_once(p_op_id) then return false; end if;
  perform public.award_points(p_amount, p_day);
  return true;
end $$;

-- Finishes a task only if it isn't finished yet (the desktop may have
-- finished it first); points only when this call finished it.
create or replace function public.finish_task(p_op_id text, p_id integer, p_points integer, p_day text)
returns boolean language plpgsql as $$
begin
  if not public.op_once(p_op_id) then return false; end if;
  update public.tasks set completed = 1 where id = p_id and completed = 0;
  if not found then return false; end if;
  perform public.award_points(p_points, p_day);
  return true;
end $$;

create or replace function public.tick_plan(p_op_id text, p_id integer, p_points integer, p_day text)
returns boolean language plpgsql as $$
begin
  if not public.op_once(p_op_id) then return false; end if;
  update public.planner_items set done = 1 where id = p_id and done = 0;
  if not found then return false; end if;
  perform public.award_points(p_points, p_day);
  return true;
end $$;

create or replace function public.add_ibadah_progress_once(
  p_op_id text, p_ibadah_id integer, p_day text, p_amount integer)
returns integer language plpgsql as $$
begin
  if not public.op_once(p_op_id) then
    return coalesce((select progress from public.ibadah_progress
                     where ibadah_id = p_ibadah_id and day = p_day), 0);
  end if;
  return public.add_ibadah_progress(p_ibadah_id, p_day, p_amount);
end $$;

revoke all on function public.op_once(text),
  public.award_points_once(text, integer, text),
  public.finish_task(text, integer, integer, text),
  public.tick_plan(text, integer, integer, text),
  public.add_ibadah_progress_once(text, integer, text, integer) from public, anon;
grant execute on function public.op_once(text),
  public.award_points_once(text, integer, text),
  public.finish_task(text, integer, integer, text),
  public.tick_plan(text, integer, integer, text),
  public.add_ibadah_progress_once(text, integer, text, integer) to authenticated;
