-- 0003: students, group access and the "Applied" list (PLAN.md §7, §9, decisions log).
--
-- Security model:
--   * Accounts are created ONLY by the server after verifying a Telegram Login Widget signature.
--     The verified Telegram id travels in auth.users.raw_app_meta_data (users can't edit it), and
--     the signup trigger copies it into profiles.telegram_user_id. Students can never set it.
--   * A student sees posts/messages/attachments only for groups they are subscribed to.
--   * Subscribing goes through join_group(), which checks Telegram membership (synced member
--     lists), an open group, or a valid access code. tg_group_members and access codes are never
--     readable by clients.

create extension if not exists pgcrypto with schema extensions;

-- ---------------------------------------------------------------------------
-- profiles
-- ---------------------------------------------------------------------------
create table if not exists public.profiles (
  user_id            uuid primary key references auth.users (id) on delete cascade,
  full_name          text check (char_length(full_name) <= 100),
  usn                text unique check (usn = upper(usn) and char_length(usn) between 5 and 20),
  department         text references public.departments (code) on update cascade,
  batch              int check (batch between 2015 and 2040),
  cgpa               numeric(4, 2) check (cgpa >= 0 and cgpa <= 10),
  tenth_pct          numeric(5, 2) check (tenth_pct >= 0 and tenth_pct <= 100),
  twelfth_pct        numeric(5, 2) check (twelfth_pct >= 0 and twelfth_pct <= 100),
  diploma            boolean not null default false,
  active_backlogs    int not null default 0 check (active_backlogs between 0 and 50),
  backlog_history    boolean not null default false,
  watched_batches    int[] not null default '{}',
  telegram_user_id   bigint unique,
  telegram_username  text,
  telegram_name      text,
  telegram_linked_at timestamptz,
  onboarded_at       timestamptz,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now()
);

drop trigger if exists profiles_updated_at on public.profiles;
create trigger profiles_updated_at before update on public.profiles
  for each row execute function public.set_updated_at();

alter table public.profiles enable row level security;
revoke all on public.profiles from anon;
revoke insert, update, delete, truncate on public.profiles from authenticated;
grant select on public.profiles to authenticated;
grant update (full_name, usn, department, batch, cgpa, tenth_pct, twelfth_pct, diploma,
              active_backlogs, backlog_history, watched_batches, onboarded_at)
  on public.profiles to authenticated;

drop policy if exists "own profile read" on public.profiles;
create policy "own profile read" on public.profiles for select to authenticated
  using (user_id = (select auth.uid()));
drop policy if exists "own profile update" on public.profiles;
create policy "own profile update" on public.profiles for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

-- Created for every new auth user. Telegram facts come only from app metadata (server-set).
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  tg jsonb := coalesce(new.raw_app_meta_data, '{}'::jsonb);
begin
  insert into public.profiles (user_id, full_name, telegram_user_id, telegram_username, telegram_name,
                               telegram_linked_at)
  values (
    new.id,
    nullif(tg ->> 'telegram_name', ''),
    nullif(tg ->> 'telegram_id', '')::bigint,
    nullif(tg ->> 'telegram_username', ''),
    nullif(tg ->> 'telegram_name', ''),
    case when tg ? 'telegram_id' then now() end
  )
  on conflict (user_id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users
  for each row execute function public.handle_new_user();

revoke execute on function public.handle_new_user() from public, anon, authenticated;

-- ---------------------------------------------------------------------------
-- group members (synced by the worker) and access codes. No client access at all.
-- ---------------------------------------------------------------------------
create table if not exists public.tg_group_members (
  group_id         bigint not null references public.tg_groups (id) on delete cascade,
  telegram_user_id bigint not null,
  primary key (group_id, telegram_user_id)
);
create index if not exists tg_group_members_user_idx on public.tg_group_members (telegram_user_id);
alter table public.tg_group_members enable row level security;
revoke all on public.tg_group_members from anon, authenticated;

create table if not exists public.group_access_codes (
  group_id   bigint primary key references public.tg_groups (id) on delete cascade,
  code_hash  text not null,              -- bcrypt via extensions.crypt()
  updated_at timestamptz not null default now()
);
alter table public.group_access_codes enable row level security;
revoke all on public.group_access_codes from anon, authenticated;

-- ---------------------------------------------------------------------------
-- subscriptions (a student's chosen groups)
-- ---------------------------------------------------------------------------
create table if not exists public.subscriptions (
  user_id    uuid not null references auth.users (id) on delete cascade,
  group_id   bigint not null references public.tg_groups (id) on delete cascade,
  via        text not null check (via in ('membership', 'open', 'code')),
  created_at timestamptz not null default now(),
  primary key (user_id, group_id)
);
alter table public.subscriptions enable row level security;
revoke all on public.subscriptions from anon;
revoke insert, update, truncate on public.subscriptions from authenticated;
grant select, delete on public.subscriptions to authenticated;

drop policy if exists "own subscriptions read" on public.subscriptions;
create policy "own subscriptions read" on public.subscriptions for select to authenticated
  using (user_id = (select auth.uid()));
drop policy if exists "own subscriptions leave" on public.subscriptions;
create policy "own subscriptions leave" on public.subscriptions for delete to authenticated
  using (user_id = (select auth.uid()));

-- ---------------------------------------------------------------------------
-- applications ("I applied" / "Not interested")
-- ---------------------------------------------------------------------------
create table if not exists public.applications (
  user_id    uuid not null references auth.users (id) on delete cascade,
  post_id    bigint not null references public.posts (id) on delete cascade,
  status     text not null check (status in ('applied', 'not_interested')),
  updated_at timestamptz not null default now(),
  primary key (user_id, post_id)
);
drop trigger if exists applications_updated_at on public.applications;
create trigger applications_updated_at before update on public.applications
  for each row execute function public.set_updated_at();

alter table public.applications enable row level security;
revoke all on public.applications from anon;
grant select, insert, update, delete on public.applications to authenticated;

drop policy if exists "own applications" on public.applications;
create policy "own applications" on public.applications for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

-- ---------------------------------------------------------------------------
-- access helpers
-- ---------------------------------------------------------------------------
create or replace function public.is_subscribed(gid bigint)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1 from public.subscriptions s
    where s.user_id = (select auth.uid()) and s.group_id = gid
  );
$$;

create or replace function public.is_group_member(gid bigint)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.profiles p
    join public.tg_group_members m on m.telegram_user_id = p.telegram_user_id
    where p.user_id = (select auth.uid()) and m.group_id = gid
  );
$$;

create or replace function public.can_join_group(gid bigint)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1 from public.tg_groups g
    where g.id = gid and g.enabled
      and (not g.require_membership or public.is_group_member(gid))
  );
$$;

-- Every enabled group with what the signed-in student can do with it.
create or replace function public.my_groups()
returns table (
  id bigint, slug text, title text, chat_kind text, group_type text,
  require_membership boolean, members_visible boolean, needs_code boolean,
  is_member boolean, subscribed boolean, can_join boolean, last_synced_at timestamptz
)
language sql
stable
security definer
set search_path = ''
as $$
  select g.id, g.slug, g.title, g.chat_kind, g.group_type,
         g.require_membership, g.members_visible,
         exists (select 1 from public.group_access_codes c where c.group_id = g.id) as needs_code,
         public.is_group_member(g.id) as is_member,
         public.is_subscribed(g.id) as subscribed,
         public.can_join_group(g.id) as can_join,
         g.last_synced_at
  from public.tg_groups g
  where g.enabled and (select auth.uid()) is not null
  order by g.title;
$$;

-- Join a group: verified member, open group, or the right access code.
create or replace function public.join_group(gid bigint, code text default null)
returns text
language plpgsql
volatile
security definer
set search_path = ''
as $$
declare
  uid uuid := (select auth.uid());
  g public.tg_groups%rowtype;
  how text;
begin
  if uid is null then
    raise exception 'not signed in' using errcode = '42501';
  end if;
  select * into g from public.tg_groups where id = gid and enabled;
  if not found then
    return 'not_found';
  end if;

  if public.is_group_member(gid) then
    how := 'membership';
  elsif code is not null and exists (
    select 1 from public.group_access_codes c
    where c.group_id = gid and c.code_hash = extensions.crypt(upper(trim(code)), c.code_hash)
  ) then
    how := 'code';
  elsif not g.require_membership and not exists (
    select 1 from public.group_access_codes c where c.group_id = gid
  ) then
    how := 'open';
  elsif code is not null then
    return 'wrong_code';
  else
    return 'not_member';
  end if;

  insert into public.subscriptions (user_id, group_id, via) values (uid, gid, how)
  on conflict (user_id, group_id) do update set via = excluded.via;
  return 'joined';
end;
$$;

-- Worker only: replace a group's member list in one transaction and drop subscriptions of
-- students who left (only those who joined through membership).
create or replace function public.replace_group_members(gid bigint, member_ids bigint[])
returns int
language plpgsql
volatile
security definer
set search_path = ''
as $$
declare
  removed int;
begin
  delete from public.tg_group_members where group_id = gid;
  insert into public.tg_group_members (group_id, telegram_user_id)
    select gid, unnest(member_ids) on conflict do nothing;
  update public.tg_groups
     set members_synced_at = now(), members_visible = true
   where id = gid;
  with gone as (
    delete from public.subscriptions s
     using public.profiles p
     where s.group_id = gid and s.via = 'membership' and p.user_id = s.user_id
       and (p.telegram_user_id is null or not (p.telegram_user_id = any (member_ids)))
    returning 1
  )
  select count(*) into removed from gone;
  return removed;
end;
$$;

-- Worker/admin only: set or clear a group's access code (stored as a bcrypt hash).
create or replace function public.set_group_access_code(gid bigint, code text)
returns void
language plpgsql
volatile
security definer
set search_path = ''
as $$
begin
  if code is null or trim(code) = '' then
    delete from public.group_access_codes where group_id = gid;
  else
    insert into public.group_access_codes (group_id, code_hash)
    values (gid, extensions.crypt(upper(trim(code)), extensions.gen_salt('bf')))
    on conflict (group_id) do update set code_hash = excluded.code_hash, updated_at = now();
  end if;
end;
$$;

revoke execute on function public.is_subscribed(bigint) from public, anon;
revoke execute on function public.is_group_member(bigint) from public, anon;
revoke execute on function public.can_join_group(bigint) from public, anon;
revoke execute on function public.my_groups() from public, anon;
revoke execute on function public.join_group(bigint, text) from public, anon;
revoke execute on function public.replace_group_members(bigint, bigint[]) from public, anon, authenticated;
revoke execute on function public.set_group_access_code(bigint, text) from public, anon, authenticated;
grant execute on function public.is_subscribed(bigint) to authenticated;
grant execute on function public.is_group_member(bigint) to authenticated;
grant execute on function public.can_join_group(bigint) to authenticated;
grant execute on function public.my_groups() to authenticated;
grant execute on function public.join_group(bigint, text) to authenticated;
grant execute on function public.replace_group_members(bigint, bigint[]) to service_role;
grant execute on function public.set_group_access_code(bigint, text) to service_role;

-- ---------------------------------------------------------------------------
-- read access to synced content: subscribed groups only
-- ---------------------------------------------------------------------------
alter table public.posts
  drop constraint if exists posts_group_fk,
  add constraint posts_group_fk foreign key (group_id) references public.tg_groups (id) on delete cascade;

drop policy if exists "subscribed read" on public.posts;
create policy "subscribed read" on public.posts for select to authenticated
  using (public.is_subscribed(group_id));

drop policy if exists "subscribed read" on public.tg_messages;
create policy "subscribed read" on public.tg_messages for select to authenticated
  using (public.is_subscribed(group_id));

drop policy if exists "subscribed read" on public.attachments;
create policy "subscribed read" on public.attachments for select to authenticated
  using (public.is_subscribed(group_id));
