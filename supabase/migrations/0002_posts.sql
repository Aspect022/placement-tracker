-- 0002: parsed posts (PLAN.md §7, §10) + default departments.
-- Clients get read access in 0003 (only for groups they are verified members of).

create table if not exists public.posts (
  id                        bigint generated always as identity primary key,
  group_id                  bigint not null,
  message_id                bigint not null,
  kind                      text not null
                            check (kind in ('opportunity', 'result', 'update', 'announcement', 'unsorted')),
  company                   text,
  role                      text,
  title                     text not null default '',
  summary                   text not null default '',
  -- criteria: NULL always means "not mentioned in the post"
  min_cgpa                  numeric(4, 2),
  min_tenth_pct             numeric(5, 2),
  min_twelfth_pct           numeric(5, 2),
  min_ug_pct                numeric(5, 2),
  max_active_backlogs       int,
  allow_history_of_backlogs boolean,
  departments               text[],
  batches                   int[],
  diploma_allowed           boolean,
  gender                    text,
  other_criteria            text,
  deadline                  timestamptz,
  compensation              text,
  location                  text,
  round_label               text,
  links                     jsonb not null default '[]',   -- [{label, url}]
  parent_post_id            bigint references public.posts (id) on delete set null,
  duplicate_of              bigint references public.posts (id) on delete set null,
  confidence                numeric(3, 2) not null default 0,
  parser                    text not null default 'rules' check (parser in ('rules', 'ai')),
  posted_at                 timestamptz not null,
  created_at                timestamptz not null default now(),
  updated_at                timestamptz not null default now(),
  unique (group_id, message_id),
  foreign key (group_id, message_id)
    references public.tg_messages (group_id, message_id) on delete cascade
);

create index if not exists posts_feed_idx on public.posts (group_id, posted_at desc);
create index if not exists posts_kind_idx on public.posts (kind, posted_at desc);
create index if not exists posts_company_idx on public.posts (lower(company)) where company is not null;
create index if not exists posts_parent_idx on public.posts (parent_post_id) where parent_post_id is not null;

drop trigger if exists posts_updated_at on public.posts;
create trigger posts_updated_at before update on public.posts
  for each row execute function public.set_updated_at();

alter table public.posts enable row level security;
revoke insert, update, delete, truncate on public.posts from anon, authenticated;
revoke select on public.posts from anon;

-- ---------------------------------------------------------------------------
-- Default departments (edit freely for your college: Table Editor -> departments).
-- ALL-CAPS aliases up to 4 letters match case-sensitively ("IS" never matches "is").
-- ---------------------------------------------------------------------------
insert into public.departments (code, name, aliases) values
  ('CSE', 'Computer Science and Engineering', array['CSE', 'CS', 'CS&E', 'Computer Science', 'Computer Science and Engineering', 'Computer Science & Engineering', 'Computer Science Engineering', 'Computer Engineering']),
  ('ISE', 'Information Science and Engineering', array['ISE', 'IS', 'IS&E', 'Information Science', 'Information Science and Engineering', 'Information Science & Engineering']),
  ('IT', 'Information Technology', array['IT', 'Information Technology']),
  ('ECE', 'Electronics and Communication Engineering', array['ECE', 'EC', 'E&C', 'E & C', 'Electronics and Communication', 'Electronics & Communication', 'Electronics and Communications']),
  ('EEE', 'Electrical and Electronics Engineering', array['EEE', 'EE', 'E&E', 'E & E', 'Electrical and Electronics', 'Electrical & Electronics', 'Electrical Engineering']),
  ('EIE', 'Electronics and Instrumentation Engineering', array['EIE', 'EI', 'E&I', 'Electronics and Instrumentation', 'Instrumentation']),
  ('ETE', 'Electronics and Telecommunication Engineering', array['ETE', 'TCE', 'Telecommunication', 'Electronics and Telecommunication']),
  ('AIML', 'Artificial Intelligence and Machine Learning', array['AIML', 'AI&ML', 'AI & ML', 'AI-ML', 'AI/ML', 'Artificial Intelligence and Machine Learning', 'Artificial Intelligence & Machine Learning']),
  ('AIDS', 'Artificial Intelligence and Data Science', array['AIDS', 'AI&DS', 'AI & DS', 'AI-DS', 'AI/DS', 'Artificial Intelligence and Data Science', 'Artificial Intelligence & Data Science', 'Data Science']),
  ('ME', 'Mechanical Engineering', array['ME', 'Mech', 'Mechanical', 'Mechanical Engineering']),
  ('CV', 'Civil Engineering', array['CV', 'Civil', 'Civil Engineering']),
  ('CH', 'Chemical Engineering', array['Chemical', 'Chemical Engineering']),
  ('BT', 'Biotechnology', array['BT', 'Biotech', 'Biotechnology', 'Bio Technology']),
  ('IEM', 'Industrial Engineering and Management', array['IEM', 'IM', 'Industrial Engineering', 'Industrial Engineering and Management']),
  ('AE', 'Aerospace Engineering', array['Aerospace', 'Aeronautical', 'Aerospace Engineering'])
on conflict (code) do nothing;
