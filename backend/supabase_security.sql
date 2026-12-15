-- supabase_security.sql
-- ─────────────────────────────────────────────────────────────
-- Locks every app table to the owner (the FIRST user created in
-- Supabase Auth) and adds the two functions the phone app calls.
-- Run by setup_supabase.py; safe to re-run after adding a table.
--
-- The desktop app connects as the table owner, so these rules
-- only limit the phone / anyone holding the public API key.
-- ─────────────────────────────────────────────────────────────

create or replace function public.is_owner() returns boolean
language sql stable security definer set search_path = ''
as $$
  select (select auth.uid()) = (select id from auth.users order by created_at limit 1)
$$;

do $$
declare t text;
begin
  for t in select tablename from pg_tables where schemaname = 'public' loop
    execute format('alter table public.%I enable row level security', t);
    execute format('drop policy if exists owner_only on public.%I', t);
    execute format('create policy owner_only on public.%I for all to authenticated '
                   'using (public.is_owner()) with check (public.is_owner())', t);
    execute format('revoke all on public.%I from anon', t);
    execute format('grant select, insert, update, delete on public.%I to authenticated', t);
  end loop;
end $$;

revoke all on all sequences in schema public from anon;
grant usage, select on all sequences in schema public to authenticated;

-- Tables the desktop creates later stay invisible to the API until this file is re-run.
alter default privileges in schema public revoke all on tables from anon, authenticated;
alter default privileges in schema public revoke all on sequences from anon, authenticated;
alter default privileges in schema public revoke all on functions from anon, authenticated, public;

-- Points only ever go up, same rule as PointsManager.award_points_flat.
create or replace function public.award_points(p_amount integer, p_day text)
returns void language sql as $$
  update public.score set total = total + p_amount where id = 1 and p_amount > 0;
  insert into public.daily_points (day, points)
    select p_day, p_amount where p_amount > 0
    on conflict (day) do update set points = public.daily_points.points + excluded.points;
$$;

-- Adds zikr count (capped at target) and awards the item's points the
-- moment it first reaches the target, same as ibadah_widget.py.
create or replace function public.add_ibadah_progress(p_ibadah_id integer, p_day text, p_amount integer)
returns integer language plpgsql as $$
declare
  v_target integer; v_points integer; v_before integer; v_after integer;
begin
  select target, points into v_target, v_points
    from public.ibadah_definitions where id = p_ibadah_id;
  if v_target is null then raise exception 'unknown ibadah id %', p_ibadah_id; end if;

  select coalesce(max(progress), 0) into v_before
    from public.ibadah_progress where ibadah_id = p_ibadah_id and day = p_day;
  v_after := least(v_before + greatest(p_amount, 0), v_target);

  insert into public.ibadah_progress (ibadah_id, day, progress)
    values (p_ibadah_id, p_day, v_after)
    on conflict (ibadah_id, day) do update set progress = excluded.progress;

  if v_before < v_target and v_after >= v_target then
    perform public.award_points(v_points, p_day);
  end if;
  return v_after;
end $$;

-- Summed here because the API returns at most 1000 rows per request.
create or replace function public.money_balance() returns double precision
language sql stable as $$ select coalesce(sum(amount), 0) from public.money_log $$;

revoke all on function public.is_owner(), public.award_points(integer, text),
  public.add_ibadah_progress(integer, text, integer), public.money_balance() from public, anon;
grant execute on function public.is_owner(), public.award_points(integer, text),
  public.add_ibadah_progress(integer, text, integer), public.money_balance() to authenticated;
