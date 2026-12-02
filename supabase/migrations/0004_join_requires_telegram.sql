-- 0004: only Telegram-verified accounts can join groups (defence in depth: even if Supabase email
-- signups were left on, such an account can't subscribe to anything).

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
  if not exists (
    select 1 from public.profiles p where p.user_id = uid and p.telegram_user_id is not null
  ) then
    return 'not_verified';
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

revoke execute on function public.join_group(bigint, text) from public, anon;
grant execute on function public.join_group(bigint, text) to authenticated;
