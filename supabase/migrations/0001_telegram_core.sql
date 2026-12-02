-- 0001: core tables for reading Telegram (PLAN.md §7, §8).
-- Run in the Supabase SQL editor (or `supabase db push`). Safe to re-run.
--
-- Security model for this migration:
--   * RLS is ON for every table.
--   * The worker uses the service-role key, which bypasses RLS.
--   * Signed-in users may READ app_settings, departments, tg_groups and sync_runs.
--   * tg_messages and attachments have NO client policies yet; read access arrives with
--     subscriptions in Phase 3 (students only see groups they are verified members of).

-- ---------------------------------------------------------------------------
-- helpers
-- ---------------------------------------------------------------------------
create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

-- ---------------------------------------------------------------------------
-- college configuration
-- ---------------------------------------------------------------------------
create table if not exists public.app_settings (
  key        text primary key,
  value      jsonb not null,
  updated_at timestamptz not null default now()
);

create table if not exists public.departments (
  code    text primary key,                 -- e.g. 'CSE'
  name    text not null,                    -- e.g. 'Computer Science and Engineering'
  aliases text[] not null default '{}'      -- e.g. {'CS','Computer Science'}
);

insert into public.app_settings (key, value) values
  ('timezone', '"Asia/Kolkata"'),
  ('usn_regex', '"^[1-4][A-Z]{2}\\d{2}[A-Z]{2,3}\\d{3}$"'),
  ('ug_percent_formula', 'null'),
  ('allowed_email_domains', '[]'),
  ('department_groups', '{}')
on conflict (key) do nothing;

-- ---------------------------------------------------------------------------
-- Telegram groups / channels followed by the reader account
-- ---------------------------------------------------------------------------
create table if not exists public.tg_groups (
  id                 bigint primary key,          -- marked peer id, e.g. -1001234567890
  slug               text not null unique check (slug ~ '^[a-z0-9][a-z0-9-]{1,48}$'),
  title              text not null,
  group_type         text not null default 'college' check (group_type in ('college', 'external')),
  chat_kind          text not null check (chat_kind in ('channel', 'supergroup', 'group')),
  username           text,                        -- public @username, if any
  internal_id        bigint,                      -- for https://t.me/c/<internal_id>/<msg>
  is_channel         boolean not null default false,  -- broadcast channel (members hidden)
  enabled            boolean not null default true,
  require_membership boolean not null default true,
  members_visible    boolean,                     -- null = not checked yet
  members_synced_at  timestamptz,
  last_message_id    bigint not null default 0,   -- sync cursor; advanced only after storing
  last_synced_at     timestamptz,
  last_error         text,                        -- error type only, never message content
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now()
);

drop trigger if exists tg_groups_updated_at on public.tg_groups;
create trigger tg_groups_updated_at before update on public.tg_groups
  for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Raw messages (kept so they can be re-parsed when the rules improve).
-- One row per LOGICAL message: an album is merged into its first message id.
-- ---------------------------------------------------------------------------
create table if not exists public.tg_messages (
  group_id          bigint not null references public.tg_groups (id) on delete cascade,
  message_id        bigint not null,              -- album: smallest message id of the album
  posted_at         timestamptz not null,
  edited_at         timestamptz,
  text              text not null default '',
  links             jsonb not null default '[]',  -- [{url, text, source: entity|text_url|button}]
  media_kind        text,                         -- photo | document | album | video | other | null
  link              text,                         -- deep link to the original Telegram message
  grouped_id        bigint,                       -- Telegram album id
  album_message_ids bigint[] not null default '{}',
  reply_to_msg_id   bigint,
  parse_status      text not null default 'pending'
                    check (parse_status in ('pending', 'parsed', 'failed', 'skipped')),
  fetched_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now(),
  primary key (group_id, message_id)
);

create index if not exists tg_messages_posted_at_idx on public.tg_messages (group_id, posted_at desc);
create index if not exists tg_messages_grouped_idx on public.tg_messages (group_id, grouped_id)
  where grouped_id is not null;
create index if not exists tg_messages_parse_idx on public.tg_messages (parse_status)
  where parse_status = 'pending';

drop trigger if exists tg_messages_updated_at on public.tg_messages;
create trigger tg_messages_updated_at before update on public.tg_messages
  for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Files attached to messages (stored in the private 'attachments' bucket)
-- ---------------------------------------------------------------------------
create table if not exists public.attachments (
  id                uuid primary key default gen_random_uuid(),
  group_id          bigint not null,
  message_id        bigint not null,              -- logical message (album root)
  source_message_id bigint not null,              -- the Telegram message that carries the file
  file_name         text,
  mime_type         text,
  size_bytes        bigint,
  storage_path      text,                         -- null when not downloaded (see skipped_reason)
  kind              text not null check (kind in ('sheet', 'pdf', 'doc', 'image', 'video', 'other')),
  skipped_reason    text,                         -- too_large | video | download_failed
  parsed_at         timestamptz,
  parse_error       text,
  created_at        timestamptz not null default now(),
  unique (group_id, source_message_id),
  foreign key (group_id, message_id)
    references public.tg_messages (group_id, message_id) on delete cascade
);

create index if not exists attachments_message_idx on public.attachments (group_id, message_id);

-- ---------------------------------------------------------------------------
-- Sync history ("last synced 12 min ago")
-- ---------------------------------------------------------------------------
create table if not exists public.sync_runs (
  id              bigint generated always as identity primary key,
  trigger         text not null default 'cli',    -- schedule | workflow_dispatch | cli
  started_at      timestamptz not null default now(),
  finished_at     timestamptz,
  status          text not null default 'running'
                  check (status in ('running', 'ok', 'partial', 'failed')),
  new_messages    int not null default 0,
  edited_messages int not null default 0,
  new_attachments int not null default 0,
  groups_ok       int not null default 0,
  groups_failed   int not null default 0,
  error           text                            -- error type/summary only
);

create index if not exists sync_runs_started_idx on public.sync_runs (started_at desc);

-- ---------------------------------------------------------------------------
-- Row Level Security
-- ---------------------------------------------------------------------------
alter table public.app_settings enable row level security;
alter table public.departments  enable row level security;
alter table public.tg_groups    enable row level security;
alter table public.tg_messages  enable row level security;
alter table public.attachments  enable row level security;
alter table public.sync_runs    enable row level security;

-- Clients never write these tables; only the worker (service role) does.
revoke insert, update, delete, truncate on
  public.app_settings, public.departments, public.tg_groups,
  public.tg_messages, public.attachments, public.sync_runs
from anon, authenticated;

-- Nothing here is readable without signing in.
revoke select on
  public.app_settings, public.departments, public.tg_groups,
  public.tg_messages, public.attachments, public.sync_runs
from anon;

drop policy if exists "signed-in read" on public.app_settings;
create policy "signed-in read" on public.app_settings for select to authenticated using (true);

drop policy if exists "signed-in read" on public.departments;
create policy "signed-in read" on public.departments for select to authenticated using (true);

drop policy if exists "signed-in read" on public.tg_groups;
create policy "signed-in read" on public.tg_groups for select to authenticated using (true);

drop policy if exists "signed-in read" on public.sync_runs;
create policy "signed-in read" on public.sync_runs for select to authenticated using (true);

-- tg_messages / attachments: intentionally no policies yet (deny all for clients).

revoke execute on function public.set_updated_at() from public, anon, authenticated;

-- ---------------------------------------------------------------------------
-- Storage: private bucket for attachments (max 20 MB per file)
-- ---------------------------------------------------------------------------
insert into storage.buckets (id, name, public, file_size_limit)
values ('attachments', 'attachments', false, 20971520)
on conflict (id) do nothing;
-- No storage.objects policies: clients get files later through short-lived signed URLs
-- created server-side for members only.
