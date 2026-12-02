# Placement Tracker: Project Plan

> One website where students in our college see every placement message from our Telegram groups, already sorted into **"you can apply"** and **"you can't apply"**, with the form links and documents attached. It also tracks shortlists from the Excel/PDF result sheets automatically.

Repository: `https://github.com/Aspect022/placement-tracker` (open source, MIT)

---

## Table of contents

1. [The problem](#1-the-problem)
2. [What the student experiences](#2-what-the-student-experiences)
3. [Core design decisions](#3-core-design-decisions)
4. [Architecture](#4-architecture)
5. [Tech stack](#5-tech-stack)
6. [Repository layout](#6-repository-layout)
7. [Data model](#7-data-model)
8. [Telegram: reading messages](#8-telegram-reading-messages)
9. [Login and group access (membership verification)](#9-login-and-group-access-membership-verification)
10. [Message parser (rule-based, no AI)](#10-message-parser-rule-based-no-ai)
11. [Eligibility engine](#11-eligibility-engine)
12. [Attachments, Excel and PDF shortlists](#12-attachments-excel-and-pdf-shortlists)
13. [Placement tracker](#13-placement-tracker)
14. [External job groups (batch-based)](#14-external-job-groups-batch-based)
15. [Website pages and UI](#15-website-pages-and-ui)
16. [Sync schedule](#16-sync-schedule)
17. [Optional AI fallback (off by default)](#17-optional-ai-fallback-off-by-default)
18. [Security and privacy](#18-security-and-privacy)
19. [Configuration and environment variables](#19-configuration-and-environment-variables)
20. [One-time setup (accounts and keys)](#20-one-time-setup-accounts-and-keys)
21. [Build phases](#21-build-phases)
22. [Testing](#22-testing)
23. [Edge cases checklist](#23-edge-cases-checklist)
24. [Costs](#24-costs)
25. [Future ideas](#25-future-ideas)

---

## 1. The problem

- Placements at our college are announced through **3–4 Telegram groups/channels**, each run a little differently.
- Hundreds of messages arrive, so students miss drives, deadlines and shortlists.
- Each post has eligibility criteria (CGPA, department, batch, backlogs, 10th/12th %). Students have to read every one to see whether it applies to them.
- Results (shortlists, selections) usually come as **Excel sheets or PDFs**. Students download each one and search for their USN by hand.

## 2. What the student experiences

1. Opens the website and **signs in with Google** (their Gmail). No new password.
2. Fills a **one-time profile**: full name, **USN**, department, batch (graduation year), CGPA, 10th %, 12th %, active backlogs.
3. **Links their Telegram account** with one click (the "Log in with Telegram" button). This proves which groups they're actually in.
4. **Selects the groups** they want in their feed. Only groups they are a member of can be selected.
5. From then on they just open the website. Everything is already synced and sorted:
   - **Eligible**: drives they can apply to, including posts that don't state criteria.
   - **Not eligible**: with the reason ("needs CGPA 8.0, you have 7.6").
   - **Results**: shortlists they appear in, matched automatically from Excel/PDF.
   - **Tracker**: their personal pipeline across all companies.
   - Every card shows the **group name**, the deadline, the **apply links** (Google Form etc.), **documents**, and a **link to the original Telegram message**.

## 3. Core design decisions

| Decision | Choice | Why |
|---|---|---|
| How messages are read | **One shared "reader" Telegram account** (a spare SIM) that is a member of all the groups, read with **Telethon** (Telegram's user API, MTProto) | Bots can't join groups we don't admin, and bots can't read history. Students never hand over their own Telegram session. |
| Student login | **Google sign-in** via Supabase Auth | No passwords to store. Can be restricted to the college email domain if needed. |
| Proving group membership | **Telegram Login Widget** (gives a signed Telegram user id) checked against the member list the reader account syncs | A student can only see groups they're really in. No OTP codes go through our site. |
| Understanding messages | **Rule-based parser** (regex + keyword lists + date parser) | No API tokens and ₹0 cost. Anything unclear goes to an **"Unsorted"** tab instead of being guessed. |
| AI | **Optional fallback, off by default**, only for messages the rules can't read | Nobody has to depend on API keys. If it's ever enabled, only the deployer needs a key, never students. |
| Where it runs | **GitHub Actions** cron (worker), **Supabase** (database + auth + storage), **Vercel** (website) | Free tiers, nobody's laptop needs to be on. |
| Eligibility evaluation | Computed **per student at view time** from parsed criteria and profile | One parsed post serves everybody, and profile changes apply instantly. |
| Shortlist matching | **USN first, name as backup** | USN is unique. Names are spelled inconsistently. |

## 4. Architecture

```
            ┌──────────────── every 30 min (GitHub Actions cron) ────────────────┐
            │                                                                    │
 Telegram   │  worker (Python)                                                   │
 groups  ◄──┼─ 1. Telethon: fetch messages newer than last_message_id per group  │
            │  2. download attachments (xlsx/csv/pdf/docx/images)                │
            │  3. rule-based parser → post (kind, company, role, criteria, links)│
            │  4. shortlist parser → rows (USN, name) from Excel/PDF             │
            │  5. sync group member ids (for membership verification)            │
            │  6. write everything to Supabase                                   │
            └──────────────────────────────┬─────────────────────────────────────┘
                                           │
                                  ┌────────▼────────┐
                                  │ Supabase        │  Postgres + Row Level Security
                                  │  - Auth (Google)│  Storage (private documents)
                                  └────────▲────────┘
                                           │
                                  ┌────────┴────────┐
 Student browser ────────────────►│ Next.js website │  Vercel
                                  │  - feed, tabs   │  - eligibility computed per student
                                  │  - tracker      │  - Telegram Login Widget verification
                                  │  - "Sync now"   │──► GitHub API workflow_dispatch
                                  └─────────────────┘
```

## 5. Tech stack

Pin exact versions in lockfiles. These were current stable at planning time (Dec 2026), so check with `npm view <pkg> version` / `pip index versions <pkg>` and use the latest patch of the same major.

**Worker (Python 3.12+)**
- `telethon` 1.46.x: Telegram user API
- `supabase` 2.34.x: database client (service role)
- `openpyxl`: `.xlsx` reading; `pandas` optional (prefer plain openpyxl + csv to keep it light)
- `pdfplumber`: text and tables from PDFs
- `python-docx`: `.docx` text
- `dateparser`: "apply by 5th Dec 11:59 PM" → datetime
- `rapidfuzz`: fuzzy company/name matching
- `python-dotenv`: local `.env`
- `pytest`: tests
- `anthropic`: **only if** AI fallback is enabled (optional extra)

**Website (TypeScript)**
- Next.js **15.5.x** (App Router) with React 19.2 and TypeScript 5.9. Avoid Next 16 for now (middleware → `proxy` rename churn).
- Tailwind CSS 4 (`@tailwindcss/postcss`)
- `@supabase/ssr` + `@supabase/supabase-js`
- `vitest` for the eligibility engine tests
- Hosting: Vercel (Hobby/free)

**Infra**
- Supabase free tier (Postgres 500 MB, Storage 1 GB, Auth)
- GitHub Actions (free and unlimited minutes for public repos)

## 6. Repository layout

```
placement-tracker/
├── README.md                    # what it is, screenshots, quick start
├── PLAN.md                      # this file
├── LICENSE                      # MIT
├── .env.example                 # every variable, with comments
├── .github/workflows/
│   ├── sync.yml                 # cron every 30 min + workflow_dispatch
│   └── ci.yml                   # pytest + vitest + typecheck on PRs
├── docs/
│   ├── SETUP.md                 # step-by-step deploy guide (accounts, keys)
│   ├── ADDING_GROUPS.md
│   └── PARSER.md                # how the rules work, how to add patterns
├── supabase/
│   ├── migrations/              # numbered SQL files (schema, RLS, functions)
│   └── seed.sql                 # departments, settings
├── worker/
│   ├── pyproject.toml / requirements.txt
│   ├── placement_tracker/
│   │   ├── __main__.py          # CLI: login | list-chats | add-group | sync | reparse | test-parse
│   │   ├── config.py
│   │   ├── db.py                # Supabase wrapper
│   │   ├── telegram.py          # client, fetching, album merge, links, downloads
│   │   ├── members.py           # member list sync
│   │   ├── parser/
│   │   │   ├── classify.py      # kind: opportunity | result | update | announcement | noise
│   │   │   ├── fields.py        # company, role, compensation, location
│   │   │   ├── criteria.py      # CGPA, %, backlogs, batches, departments
│   │   │   ├── dates.py         # deadlines
│   │   │   ├── links.py         # URLs from entities/buttons
│   │   │   └── __init__.py      # parse_message() → ParsedPost + confidence
│   │   ├── shortlists.py        # Excel/CSV/PDF → rows (usn, name)
│   │   ├── linking.py           # attach updates/results to the original drive
│   │   ├── ai_fallback.py       # optional; imported only if ENABLE_AI=true
│   │   └── sync.py              # orchestrates one run
│   └── tests/
│       ├── fixtures/messages/   # real (anonymised) messages + expected JSON
│       ├── fixtures/sheets/     # sample xlsx/csv/pdf shortlists
│       └── test_*.py
└── web/
    ├── package.json
    ├── middleware.ts            # Supabase session refresh, route protection
    ├── app/
    │   ├── page.tsx             # landing → redirect to /feed when signed in
    │   ├── login/               # Google sign-in
    │   ├── auth/callback/       # OAuth callback (+ email-domain check)
    │   ├── onboarding/          # profile form
    │   ├── groups/              # Telegram link + choose groups
    │   ├── feed/                # tabs: Eligible | Not eligible | Results | Updates | Unsorted
    │   ├── tracker/             # pipeline + "where am I stuck"
    │   ├── profile/
    │   └── api/
    │       ├── telegram/callback/route.ts   # verify Login Widget hash, link account
    │       └── sync/route.ts                # "Sync now" → GitHub workflow_dispatch
    └── lib/
        ├── supabase/{client,server,admin}.ts
        ├── eligibility.ts       # pure function + tests
        └── types.ts
```

## 7. Data model

All tables live in `public` with **Row Level Security on**. The worker uses the service-role key (bypasses RLS). The website uses the anon/publishable key plus the student's session.

### Tables

| Table | Purpose | Key columns |
|---|---|---|
| `departments` | Canonical department list + aliases (editable per college) | `code` PK, `name`, `aliases text[]` |
| `app_settings` | College-level config | `key` PK, `value jsonb`. Keys: `usn_regex`, `timezone`, `ug_percent_formula`, `allowed_email_domains` |
| `tg_groups` | Groups/channels the reader account follows | `id` (Telegram peer id, e.g. `-100…`), `slug`, `title`, `group_type` (`college` \| `external`), `username`, `internal_id` (for `t.me/c/` links), `is_channel`, `enabled`, `require_membership`, `members_visible`, `members_synced_at`, `last_message_id`, `last_synced_at` |
| `tg_group_members` | Telegram user ids of each group's members (worker-written, **no client access**) | PK (`group_id`, `telegram_user_id`) |
| `tg_messages` | Raw messages (kept so they can be re-parsed when rules improve) | PK (`group_id`, `message_id`), `posted_at`, `edited_at`, `text`, `media_kind`, `link`, `grouped_id`, `parse_status` |
| `attachments` | Files on messages | `id`, `group_id`, `message_id`, `file_name`, `mime_type`, `size_bytes`, `storage_path` (private bucket), `kind` (`sheet`\|`pdf`\|`doc`\|`image`\|`other`), `parsed_at`, `parse_error` |
| `posts` | Parsed result of a message | `id`, `group_id`, `message_id`, `kind` (`opportunity`\|`result`\|`update`\|`announcement`\|`unsorted`), `company`, `role`, `title`, `summary`, criteria columns (below), `deadline`, `compensation`, `location`, `links jsonb [{label,url}]`, `parent_post_id`, `confidence` (0–1), `parser` (`rules`\|`ai`), `posted_at`, `duplicate_of` |
| `shortlists` | One per result sheet | `id`, `post_id`, `attachment_id`, `company`, `round_label` ("Online test", "Final selects"), `row_count`, `usn_column`, `name_column` |
| `shortlist_entries` | Rows from a result sheet (**no client access**) | `shortlist_id`, `usn_norm`, `name_norm`, `raw jsonb` (optional, consider not storing) |
| `profiles` | One per student, created by trigger on signup | `user_id` PK, `email`, `full_name`, `usn` (unique, uppercase), `department` → `departments`, `batch`, `cgpa`, `tenth_pct`, `twelfth_pct`, `diploma` bool, `active_backlogs`, `watched_batches int[]` (for external groups), `telegram_user_id` (unique), `telegram_username`, `telegram_linked_at` |
| `subscriptions` | Groups in a student's feed | PK (`user_id`, `group_id`) |
| `applications` | Tracker: one row per student per drive | `user_id`, `post_id`, `status`, `current_round`, `source` (`manual`\|`auto`), `updated_at` |
| `application_events` | Tracker history | `id`, `application_id`, `status`, `round_label`, `shortlist_id`, `created_at`, `note` |
| `sync_runs` | Sync history ("last synced 12 min ago") | `id`, `trigger`, `started_at`, `finished_at`, `status`, `new_messages`, `new_posts`, `error` |

**Criteria columns on `posts`.** `NULL` always means "not mentioned in the post":
`min_cgpa numeric`, `min_tenth_pct`, `min_twelfth_pct`, `min_ug_pct`, `max_active_backlogs int`, `allow_history_of_backlogs bool`, `departments text[]` (codes), `batches int[]`, `diploma_allowed bool`, `gender text`, `other_criteria text` (anything the rules saw but can't evaluate, shown to the student).

### RLS rules (important)

- `departments`, `app_settings`, `tg_groups`, `sync_runs`: readable by any signed-in user.
- `tg_messages`, `posts`, `attachments`, `shortlists`: readable only if the student is **subscribed** to that group. Use a `security definer` function `is_subscribed(group_id)`.
- `tg_group_members`, `shortlist_entries`: **no client policies at all**. Students reach them only through `security definer` functions that return their own results:
  - `can_join_group(gid)`: true if the group is enabled and either `require_membership = false` or the student's `telegram_user_id` is in `tg_group_members`.
  - `my_groups()`: groups with `subscribed` / `can_join` flags.
  - `my_shortlist_hits()`: shortlists where the student's USN (or name) appears, with match type.
- `profiles`: students can select/update **their own row only**, and only these columns: `full_name, usn, department, batch, cgpa, tenth_pct, twelfth_pct, diploma, active_backlogs, watched_batches`. Use column grants:
  ```sql
  revoke insert, update, delete on public.profiles from authenticated, anon;
  grant update (full_name, usn, department, batch, cgpa, tenth_pct, twelfth_pct,
                diploma, active_backlogs, watched_batches) on public.profiles to authenticated;
  ```
  **The Telegram columns are only ever set by the server** after verifying the widget signature, so a student can't claim someone else's Telegram id.
- `subscriptions`: insert allowed only `with check (user_id = auth.uid() and can_join_group(group_id))`. Students can delete their own.
- `applications` / `application_events`: own rows only.
- Postgres grants `EXECUTE` on functions to `PUBLIC` by default. **Revoke from `public, anon`** and grant to `authenticated` explicitly. Worker-only functions (e.g. `replace_group_members(gid, ids bigint[])`) are granted to `service_role` only.
- Profile row creation: `after insert on auth.users` trigger (`security definer`) inserts `profiles(user_id, email, full_name)`.

## 8. Telegram: reading messages

**Reader account.** Use a dedicated Telegram account on a spare SIM, not anyone's personal one, because its session string gives full access to the account. It joins every placement group/channel.

**API credentials.** Get `api_id` and `api_hash` from <https://my.telegram.org> → API development tools, using the reader account.

**Session string.** `python -m placement_tracker login` runs Telethon interactively (phone → code → 2FA password) and prints a `StringSession`. Store it as the `TG_SESSION` secret. Never print it in CI logs.

**Adding groups.**
- `python -m placement_tracker list-chats` lists dialogs (id, title, type, member count).
- `python -m placement_tracker add-group <id> --slug placement-cell --type college [--no-membership-check]` inserts into `tg_groups`.

**Fetching (per group, per run):**
- With `StringSession` the entity cache is empty, so call `await client.get_dialogs()` once at startup before resolving ids.
- First run: `iter_messages(entity, reverse=True, offset_date=now - INITIAL_BACKFILL_DAYS)`.
- Later runs: `iter_messages(entity, reverse=True, min_id=last_message_id)`.
- Cap at `MAX_MESSAGES_PER_RUN` (e.g. 500). Remaining messages are picked up next run.
- **Albums:** messages sharing `grouped_id` are merged into one logical message (caption + all attachments), keyed by the first message id.
- **Edits:** each run also re-checks the last ~3 days of messages. If `edit_date` is newer than the stored `edited_at`, re-parse (deadlines get extended this way).
- **Links:** collect from `message.entities` (`MessageEntityUrl` text, `MessageEntityTextUrl.url`) and inline buttons (`message.buttons[*][*].url`), not only from plain text.
- **Message deep link:** public `@username` → `https://t.me/<username>/<id>`, private → `https://t.me/c/<internal_id>/<id>` (works for members). `internal_id` comes from `telethon.utils.resolve_id(peer_id)`.
- **Attachments:** download documents and photos ≤ 20 MB (`message.download_media(file=bytes)`), upload to the private Supabase Storage bucket `attachments/<group_id>/<message_id>/<file_name>`, and record them in `attachments`.
- Update `last_message_id` **only after** a message is stored, so a crash doesn't skip messages.
- Handle `FloodWaitError` by sleeping `e.seconds` if short, otherwise stopping the run cleanly.

**Member sync** (for groups with `require_membership = true`, at most every 6 hours):
- `async for u in client.iter_participants(entity)` → ids → `rpc('replace_group_members', {gid, member_ids})`.
- That function replaces the list in one transaction **and removes subscriptions of students who left the group**.
- If Telegram refuses (`ChatAdminRequiredError`: broadcast **channels** hide subscribers from non-admins, and some groups hide members), set `members_visible = false` and log it. The admin then decides: set `require_membership = false` for that group and rely on Google sign-in plus `allowed_email_domains` instead.

> ⚠️ Check early: are our placement sources **groups** or **channels**? Channels can't be membership-verified without admin rights. See §9.

## 9. Login and group access (membership verification)

1. **Google sign-in** (Supabase Auth, Google provider). In `/auth/callback`, if `allowed_email_domains` is set and the email doesn't match, sign out and show "Use your college email".
2. **Link Telegram** on `/groups`:
   - Create a bot with @BotFather (it is only used for login, it never joins groups), then `/setdomain` → the deployed domain.
   - Embed the widget: `<script async src="https://telegram.org/js/telegram-widget.js?22" data-telegram-login="<BOT_USERNAME>" data-size="large" data-auth-url="https://<domain>/api/telegram/callback" data-request-access="write">`.
   - `/api/telegram/callback` verifies the signature:
     - `data_check_string` = all received fields except `hash`, sorted by key, joined as `key=value` with `\n`.
     - `secret_key = SHA256(bot_token)`.
     - Valid if `hex(HMAC_SHA256(secret_key, data_check_string)) == hash` (constant-time compare) and `auth_date` is under 24 h old.
   - On success, using the **service role**, set `profiles.telegram_user_id/username/linked_at` for the signed-in user. If that Telegram id is already linked to another account, refuse.
   - The widget doesn't work on `localhost`. For local testing use a tunnel (cloudflared/ngrok) or a Vercel preview deployment, and register that domain with BotFather.
3. **Choose groups.** `my_groups()` lists every enabled group with `can_join`. The Join button inserts into `subscriptions`, and RLS re-checks `can_join_group`. Groups the student isn't a member of show "You're not a member of this Telegram group".
4. Membership is re-checked every member sync, so leaving the Telegram group removes access.

**Rejected alternative:** students logging in with their own Telegram phone + OTP on our site so we read as them. It would mean storing everyone's full-access Telegram sessions, it looks exactly like a phishing flow, and Telegram may flag it. Don't do it.

## 10. Message parser (rule-based, no AI)

Pure functions in `worker/placement_tracker/parser/`, fully unit-tested on real fixtures. Output is a `ParsedPost` plus a `confidence` score. **If confidence is below the threshold (≈0.5) or kind is unclear → `kind = 'unsorted'`.** Unsorted posts still appear (with links and the Telegram link) in an "Unsorted" tab. Never guess silently.

### 10.1 Normalisation
Lowercase copy for matching. Collapse whitespace. Normalise unicode bullets, `≥`/`>=`/`above`/`and above`/`minimum`/`atleast`, and `%`/`percent`/`per cent`. Strip emoji for matching but keep the original for display.

### 10.2 Classify `kind` (keyword scores; highest wins, ties → unsorted)
| kind | strong signals |
|---|---|
| `opportunity` | `hiring`, `drive`, `registration`, `register`, `apply`, `eligibility`, `ctc`, `stipend`, `package`, `job description`, `jd`, `internship`, `role`, `last date`, a Google Form link |
| `result` | `shortlist(ed)`, `selected`, `results`, `list of students`, `qualified`, `cleared`, `congratulations`, **and** an attached `.xlsx/.csv/.pdf` |
| `update` | `reschedul`, `postpone`, `extended`, `venue`, `reminder`, `rescheduled`, `timings`, `round 2`, `interview schedule` (no new registration link) |
| `announcement` | general notices (`training`, `workshop`, `session`, `orientation`, `mandatory`) |
| `noise` → not stored as a post | < 15 chars, only emoji/stickers, `ok`, `thanks`, `noted`, `👍` |

### 10.3 Fields
- **Company:**
  1. Labelled: `company( name)?\s*[:\-–]\s*(.+)`, `organi[sz]ation\s*[:\-]`, `hiring (?:by|at)\s+(.+)`, `#CompanyName` hashtag.
  2. The bold/first line, if it's short (≤ 6 words) and Title Case.
  3. Fuzzy match (`rapidfuzz`, ≥ 90) against companies seen before, to normalise spelling ("TCS", "Tata Consultancy Services" via an aliases map).
- **Role:** `role|designation|position|profile|job title\s*[:\-]\s*(.+)`.
- **Compensation:** `ctc|package|stipend|salary` followed by the amount (`\d+(\.\d+)?\s*(lpa|lakhs?|k|/month|per month|inr)`). Keep it as display text.
- **Location:** `location|job location|place of posting\s*[:\-]\s*(.+)`.
- **Links:** all URLs from §8, labelled by domain: `forms.gle`/`docs.google.com/forms` → "Apply (Google Form)", `drive.google.com` → "Document", `unstop`, `hackerearth`, `superset`, `linkedin`, careers pages → "Apply". Deduplicate. Telegram attachments → "Document: <file_name>".

### 10.4 Criteria (`criteria.py`)
- **CGPA:** `(cgpa|cpi|gpa)\s*(of|>=|≥|above|minimum|min\.?|:)?\s*(\d{1,2}(\.\d{1,2})?)` and the reverse order (`7.5 cgpa and above`). Accept 0–10 only.
- **Percentages:** `(10th|sslc|x)\s*[:\-]?\s*(\d{2,3})\s*%`, `(12th|puc|hsc|xii|diploma)\s*…`, `(ug|graduation|be|b\.?tech)\s*…%`.
  - `"60% throughout"` / `"60% in 10th, 12th and UG"` → set all three.
  - **UG % vs CGPA:** store `min_ug_pct`. The eligibility engine converts using the college formula in `app_settings.ug_percent_formula` (e.g. VTU `pct = (cgpa - 0.75) * 10`). If no formula is configured → status `check`.
- **Backlogs:** `no (active|current|standing) backlogs?` → `max_active_backlogs = 0`. `no history of backlogs` → `allow_history_of_backlogs = false`. `max(imum)? (\d) backlogs?` → that number.
- **Batches:** `(20\d{2})\s*(batch|passout|pass-out|graduates?)`, `(batch|passing out|yop|year of passing)\s*[:\-]?\s*(20\d{2})(\s*(&|and|/|,)\s*20\d{2})*`, `'26 batch`, `2025-26 passouts` (→ 2026). Multiple years → array.
- **Departments:**
  - Match tokens and phrases against `departments.aliases` (word-boundary, case-insensitive; build one regex per department).
  - Group words map to sets, defined in `app_settings.department_groups`: `circuit branches` → CSE, IT, ECE, EEE, EIE, AIDS, AIML; `CS & allied` → CSE, IT, AIDS, AIML; `all branches` / `all departments` / `any branch` → `NULL` (open).
  - Only look for departments inside an eligibility context (lines containing `eligible`, `branch`, `department`, `stream`, `discipline`, or a bullet list under an "Eligibility" heading), so a company name like "ECE Solutions" doesn't trip it.
- **Anything else** that looks like a criterion (`female candidates only`, `no gap`, `diploma students not eligible`, `bond`) → `gender`, `diploma_allowed`, or appended to `other_criteria`.

### 10.5 Deadline (`dates.py`)
- Find lines containing `last date|deadline|apply by|register by|before|on or before|closes`, then run `dateparser.parse(…, settings={'TIMEZONE': 'Asia/Kolkata', 'RETURN_AS_TIMEZONE_AWARE': True, 'PREFER_DATES_FROM': 'future', 'RELATIVE_BASE': message.date})`.
- Handle `5th Dec`, `05/12/2026` (**day-first**, set `DATE_ORDER: 'DMY'`), `tomorrow 10 AM`, `today EOD` (→ 23:59).
- No time given → 23:59 IST that day.

### 10.6 Linking updates and results to the original drive (`linking.py`)
- For `update`/`result` posts, find a company name in the text, then the most recent `opportunity` post (same group first, then any group) in the last 60 days with fuzzy company score ≥ 85 → `parent_post_id`.
- A reply to a message (`reply_to_msg_id`) is the strongest signal. Use it first.

### 10.7 Duplicates across groups
Same drive forwarded to several groups: if company + role match (fuzzy ≥ 90) and the posts are within 3 days of each other or share an apply URL → set `duplicate_of`. The UI shows one card with "Also posted in: <group>".

### 10.8 Tooling
- `python -m placement_tracker test-parse fixtures/messages/xyz.txt` prints the parsed JSON (for writing new rules quickly).
- `python -m placement_tracker reparse --since 30d` re-runs the parser on stored raw messages after rules improve.

## 11. Eligibility engine

`web/lib/eligibility.ts`, a pure function with vitest tests (mirror it in Python only if the worker ever needs it):

```ts
type Status = 'eligible' | 'open' | 'check' | 'ineligible';
evaluate(post, profile, settings) → { status, reasons: string[], warnings: string[] }
```

Rules, applied to each criterion that is **not null** on the post:
| Criterion | Fails when |
|---|---|
| `min_cgpa` | `profile.cgpa < min_cgpa` |
| `min_tenth_pct` / `min_twelfth_pct` | profile % lower |
| `min_ug_pct` | converted CGPA % lower (formula from settings). No formula → `check` |
| `max_active_backlogs` | `profile.active_backlogs > max` |
| `departments` | `profile.department ∉ departments` |
| `batches` | `profile.batch ∉ batches` (college groups) |
| `diploma_allowed = false` | `profile.diploma = true` |
| `gender` / `other_criteria` | never auto-fails → `check` with the text shown |

- Any failure → `ineligible` + reasons ("Needs CGPA ≥ 8.0 (you: 7.6)").
- A needed profile field is empty → `check` ("Add your 12th % to check this").
- Criteria present and all pass → `eligible`.
- **No criteria at all → `open`**, shown together with eligible.
- **Main tab = eligible + open + check.** The "Not eligible" tab = ineligible.
- Compare with no rounding (7.49 < 7.5). Show the exact numbers.

## 12. Attachments, Excel and PDF shortlists

**Yes, this runs fully in the cloud, automatically, without AI.**

### 12.1 Reading the files (`shortlists.py`)
| Format | How |
|---|---|
| `.xlsx` | `openpyxl.load_workbook(read_only=True, data_only=True)`, **all sheets** |
| `.xls` (old) | `xlrd` if needed (or ask placement cell to use xlsx; log as unsupported) |
| `.csv` | `csv` module, sniff the delimiter |
| `.pdf` (text) | `pdfplumber` → `page.extract_tables()`. If there are no tables, fall back to line text + USN regex |
| scanned PDF / images | **Not supported in v1.** Mark `parse_error = 'no_text'` and show "Check this file manually" with the link |
| `.docx` | `python-docx` tables |

### 12.2 Finding the right columns
- Scan the first ~15 rows of each sheet for a **header row**: a cell matching
  - USN: `usn|u\.s\.n|university seat( number)?|reg(istration)?\.? ?no|register number|roll ?no|enrol?lment`
  - Name: `(student|candidate)?\s*name|full name`
  - (optional) Email: `e-?mail`
- No header row found → detect columns by **content**: a column where ≥ 60% of cells match `app_settings.usn_regex` (VTU-style example: `^[1-4][A-Z]{2}\d{2}[A-Z]{2,3}\d{3}$`, e.g. `1RV21CS001`) is the USN column.
- Handle merged title rows, blank rows, and multiple tables per sheet.

### 12.3 Normalising
- **USN:** uppercase, remove spaces/hyphens/dots.
- **Name:** casefold, strip titles (Mr/Ms), remove dots, collapse spaces, then sort tokens (so "Kumar R" == "R Kumar").

### 12.4 Matching a student (via `my_shortlist_hits()`)
1. **USN exact match → `confirmed`.** If the row also has a name and it disagrees badly, still confirmed (USN wins) but log it.
2. No USN column, **name exact (token-sorted) match → `likely`** ("Name match, verify in the sheet").
3. Fuzzy name ≥ 92 → `possible`, shown only as a hint.
4. Multiple students with the same name → never auto-confirm.

### 12.5 Round labels
From the message/filename: `online test|oa|aptitude`, `technical|tech round|interview round \d`, `hr`, `final|selected|offer` → `round_label`. Unknown → "Shortlist".

### 12.6 Storing rows
- Store only `usn_norm` and `name_norm` per row in `shortlist_entries` (no client policies), plus the file in the private bucket.
- Students only ever see **their own** hit.
- New students who sign up later still get matched against past lists.

## 13. Placement tracker

Per student, per drive (`applications`):

```
Eligible → Interested → Applied → Shortlisted (round 1, 2, …) → Selected
                                     └──────→ Not shortlisted
                     (or: Withdrew / Missed deadline)
```

- **Manual:** "I applied" / "Not interested" buttons on each card. These are the only stages that can't be automated.
- **Automatic from shortlists:**
  - A `confirmed` hit on a shortlist linked to that drive → `shortlisted` with `current_round`, plus an `application_events` row.
  - A hit on a "final/selected/offer" list → `selected`.
  - Student marked **Applied**, a list for that drive and round arrives, and they're **not** in it → `probably not shortlisted`. Shown as a soft status the student can correct, because lists are sometimes split across files.
  - A hit on a drive the student never marked → auto-create the application as `shortlisted` (they obviously applied).
- **Deadline passed** while `interested` → `missed deadline` (soft).

**Tracker page:**
- Funnel counts: eligible → applied → shortlisted → selected.
- Per-round breakdown, e.g. "OA cleared 5/9, technical cleared 1/4". **"Where you're stuck"** = the stage with the biggest drop-off.
- A timeline per company (from `application_events`).
- Upcoming deadlines for drives marked `interested`.

## 14. External job groups (batch-based)

- `tg_groups.group_type = 'external'`. These groups post off-campus/fresher jobs with **batch** info but no names or shortlists.
- Students set **"Batches I want to see"** (`profiles.watched_batches`, e.g. `[2026, 2027]`), because a 2026 student can often apply to 2025/26/27 fresher roles.
- Eligibility for external posts:
  - Post batches intersect `watched_batches` → eligible.
  - No batch mentioned → open.
  - Otherwise → not eligible.
  - CGPA/department rules still apply if stated.
- No shortlist matching. The tracker supports manual statuses only.
- **Build this after the college groups work** (Phase 4).

## 15. Website pages and UI

| Route | Content |
|---|---|
| `/` | Landing: what it is, "Sign in with Google" |
| `/login` | Google button |
| `/onboarding` | Profile form (required before the feed): name, USN (validated against `usn_regex`), department (dropdown from `departments`), batch, CGPA, 10th, 12th, diploma, active backlogs |
| `/groups` | Step 1: Link Telegram (widget). Step 2: group list with Join/Leave, member status, last synced |
| `/feed` | Tabs: **Eligible** (eligible + open + check) · **Not eligible** · **Results** (my shortlist hits) · **Updates** · **Unsorted**. Filters: group, kind, deadline (upcoming/past), search |
| `/tracker` | Funnel, stuck point, per-company timeline |
| `/profile` | Edit profile, watched batches, unlink Telegram, delete account |

**Feed card:**
```
┌──────────────────────────────────────────────────────────┐
│ Acme Corp · SDE Intern                 ⏰ Closes in 2 days │
│ CGPA ≥ 7.5 · CSE/IT/ECE · 2026 · No active backlogs       │
│ ✅ Eligible            (or ❌ Needs CGPA 8.0 — you: 7.6)  │
│ [Apply (Google Form)] [JD.pdf] [Open in Telegram]         │
│ ▸ 2 updates (deadline extended, OA on 12 Dec)            │
│ ▸ Show original message                                   │
│ 📍 Placement Cell Official · 2 Dec, 4:12 PM               │
│ [I applied] [Not interested]                              │
└──────────────────────────────────────────────────────────┘
```
- Group name at the bottom of every card (as requested).
- Sort: open deadlines soonest first, then newest. Past deadlines move to a "Past" filter after 2 days.
- Header: "Last synced 12 min ago" + **Sync now** button.
- Mobile-first, since most students will open it on their phone. Support dark mode.

**Visual direction (maintainer's call):** minimal and restrained, like Swiggy / Claude / ChatGPT. Use 2–4 colours in total, leaning dark: a near-black/neutral base, white text, **green** as the one accent ("eligible", primary actions) and **red** only for "not eligible" or errors. No gradients, no glassmorphism, no emoji-heavy UI, no generic "AI landing page" look. Use typography and spacing for hierarchy, not colour. Follow the design guidance in https://github.com/leonxlnx/taste-skill (read as guidance; nothing from it is installed or executed).

## 16. Sync schedule

- **`.github/workflows/sync.yml`:**
  - `on: schedule: cron: '*/30 * * * *'` + `workflow_dispatch`.
  - `concurrency: { group: sync, cancel-in-progress: false }`.
  - Python setup + pip cache, then `python -m placement_tracker sync`.
  - Secrets come from repo **Actions secrets**.
- **"Sync now" button** → `POST /api/sync`: signed-in users only, refused if the last run started < 10 min ago, then calls `POST https://api.github.com/repos/<owner>/<repo>/actions/workflows/sync.yml/dispatches` with a fine-grained PAT (Actions: write on this repo only).
- GitHub cron can run 5–15 min late at busy times. That's fine.
- ⚠️ GitHub **disables scheduled workflows after 60 days with no repo activity** in public repos. Mitigations: normal commits, or an external free cron (cron-job.org) that calls the dispatch endpoint. Document this in SETUP.md.
- Each run writes a `sync_runs` row (status, counts, error). On error, the website shows "Last sync failed at …".

## 17. Optional AI fallback (off by default)

- `ENABLE_AI=false` by default. When `true`, **only** posts the rules marked `unsorted` (or confidence < threshold) are sent, capped at `AI_MAX_PER_RUN` (e.g. 20).
- Uses the official Anthropic Python SDK (`anthropic`):
  - **Structured outputs** (`output_config={"format": {"type": "json_schema", "schema": …}}`) with the same fields as `ParsedPost`.
  - Model from `CLAUDE_MODEL`.
  - Low effort (`output_config.effort = "low"`).
- Default model is `claude-opus-5-5` ($4 / $20 per million tokens); `claude-haiku-5-5` is far cheaper ($0.10 / $0.50) and is enough for extraction. The deployer chooses.
- Check `stop_reason`. On `"refusal"` keep the post as unsorted.
- Only the **deployer** needs `ANTHROPIC_API_KEY`. Students never do. With 10–20 unsorted messages a day, the cost is negligible either way.
- Results are stored with `parser = 'ai'` so they're visible and auditable.

## 18. Security and privacy

- **Code public, data private.** Never commit `.env`, session strings, exported messages, or real shortlists. Test fixtures must be **anonymised** (fake names/USNs).
- `.gitignore`: `.env*` (except `.env.example`), `*.session`, `worker/tmp/`, `fixtures/private/`.
- `TG_SESSION` = full access to the reader account. Keep it in GitHub Actions secrets only. Secrets aren't passed to workflows triggered from forks. Never log it. Never use `pull_request_target` in workflows.
- **Actions logs are public on public repos.** The worker logs counts, ids and error types only: never message text, file names, sender names or student data.
- Service-role key: worker and server-side API routes only. **Never** in `NEXT_PUBLIC_*`.
- Every table has RLS. Members and shortlist rows are reachable only through functions that return the caller's own data.
- Telegram linking is verified server-side (HMAC), and one Telegram id maps to one account.
- Optional `allowed_email_domains` restricts signup to college emails.
- Placement data stays behind login. Nothing is publicly indexable (`robots: noindex` on app pages).
- "Delete my account" removes the profile, subscriptions and applications (cascades from `auth.users`).
- Respect the groups: this is a reader for members, not a re-publisher. Don't post content anywhere public.

## 19. Configuration and environment variables

**Worker (`worker/.env`, GitHub Actions secrets)**
| Variable | Example | Notes |
|---|---|---|
| `TG_API_ID` / `TG_API_HASH` | | my.telegram.org |
| `TG_SESSION` | | from `login` command; secret |
| `SUPABASE_URL` | `https://xyz.supabase.co` | |
| `SUPABASE_SERVICE_ROLE_KEY` | | secret (or new-style secret key) |
| `INITIAL_BACKFILL_DAYS` | `14` | first sync only |
| `MAX_MESSAGES_PER_RUN` | `500` | |
| `MAX_ATTACHMENT_MB` | `20` | |
| `MEMBER_SYNC_HOURS` | `6` | |
| `ENABLE_AI` | `false` | |
| `ANTHROPIC_API_KEY` / `CLAUDE_MODEL` / `AI_MAX_PER_RUN` | | only if AI on |

**Website (Vercel env)**
| Variable | Notes |
|---|---|
| `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` | public (anon/publishable key) |
| `SUPABASE_SERVICE_ROLE_KEY` | server only (Telegram link route) |
| `TELEGRAM_BOT_TOKEN` | server only, for widget verification |
| `NEXT_PUBLIC_TELEGRAM_BOT_USERNAME` | widget |
| `GITHUB_DISPATCH_TOKEN`, `GITHUB_REPO` (`Aspect022/placement-tracker`) | Sync now |
| `SYNC_COOLDOWN_MINUTES` | default 10 |

College-specific values (`timezone`, `usn_regex`, `ug_percent_formula`, `department_groups`, `allowed_email_domains`) live in `app_settings` / `departments`, so another college can fork without code changes.

## 20. One-time setup (accounts and keys)

Write this as `docs/SETUP.md` with screenshots later.
1. **Reader Telegram account:** spare SIM, join all placement groups.
2. **my.telegram.org** → API development tools → `api_id`, `api_hash`.
3. **Supabase:** new project (region: Mumbai `ap-south-1`) → run the migrations → Storage: create private bucket `attachments`.
4. **Google OAuth:**
   - In Google Cloud Console, create an OAuth client (Web). Authorised redirect URI = `https://<project>.supabase.co/auth/v1/callback`.
   - In Supabase → Auth → Providers → Google, paste the client id/secret.
   - In Supabase → Auth → URL config, add the site URL + `http://localhost:3000`.
5. **Telegram bot for login:** @BotFather → `/newbot` → token, then `/setdomain` → the Vercel domain.
6. **Worker locally (Windows PowerShell):**
   ```powershell
   cd worker
   py -3.12 -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python -m placement_tracker login        # → paste TG_SESSION into worker\.env
   python -m placement_tracker list-chats
   python -m placement_tracker add-group <id> --slug <slug> --type college
   python -m placement_tracker sync
   ```
7. **GitHub:** repo → Settings → Secrets and variables → Actions → add the worker secrets. Run "Sync" manually once.
8. **Vercel:** import the repo, root directory `web`, add the env vars, deploy. Then update the Supabase redirect URLs and the BotFather domain.
9. **Fine-grained PAT** (Actions: read/write, this repo only) → `GITHUB_DISPATCH_TOKEN` in Vercel.

## 21. Build phases

Each phase ends with working, tested, committed and pushed code.

### Decisions log (Dec 2026, agreed with the maintainer)

- **MVP first.** The first release is: Google login → profile → link Telegram + choose groups → synced feed with **Eligible**, **Not eligible** and **Applied** sections (plus Unsorted). A card opens a detail view with every link/document and an **"I applied"** button. Shortlists, the tracker funnel and external groups come after the MVP.
- **No email-domain restriction** on signup. Access to placement data is gated by **Telegram membership verification** instead (only registered students are added to the groups), so membership checks are part of the MVP.
- **Students only use the website; nobody but the deployer forks or sets anything up.** `docs/SETUP.md` is for the one person running an instance.
- **Telegram is the only login (replaces Google sign-in).** One click on "Log in with Telegram" both signs the student in and proves their Telegram id, so the groups they belong to appear straight away. How:
  1. The Telegram Login Widget posts the signed payload to `/api/telegram/callback`, which verifies the HMAC and `auth_date` (< 24 h) server-side.
  2. Using the service role, the server finds or creates the Supabase Auth user for that Telegram id (synthetic, non-deliverable email `tg-<id>@telegram.invalid`, `email_confirm: true`) and sets `profiles.telegram_user_id`. This is the only way that column is set.
  3. It mints a session with `auth.admin.generateLink({type: 'magiclink'})` and immediately exchanges the token with `auth.verifyOtp` on the server, which sets the session cookies. No email is ever sent.
  4. **Supabase Auth → "Allow new users to sign up" is turned off**, so accounts can only be created by that route (the admin API still works).
  - Telegram's widget only gives the user's id/name, not their chat list. "Their groups appear" works by matching that id against the member lists the reader account syncs.
- **Broadcast channels hide their members.** For a source that is a channel, either (a) make the reader account a channel admin so members can be listed, or (b) mark it `require_membership = false` and protect it with an **access code** posted inside the channel (only members can read it; stored hashed in `app_settings`, rotated when needed). Decided per source once `list-chats` shows what each one is.
- **No CGPA → % formula** for our college. `ug_percent_formula` stays empty, so UG-% criteria show as `check`.
- **Photos are uploaded** to Storage too (drive posters are often images), within `MAX_ATTACHMENT_MB`.
- **Public CI logs:** the worker logs only counts, ids and error types. No message text, file names or sender names.
- **`login` writes `TG_SESSION` into `worker/.env`** instead of printing it. `--print` shows it once for copying into GitHub secrets.
- Python: 3.12+ (CI runs 3.12).

| Phase | Scope | Done when |
|---|---|---|
| **0. Scaffold** | Repo layout, README, LICENSE, `.gitignore`, `.env.example`, CI skeleton | `pytest` and `npm run build` pass on empty projects |
| **1. Read Telegram** | Migrations (groups, messages, attachments, sync_runs), CLI `login/list-chats/add-group/sync`, album merge, links, attachment upload, `sync.yml` | A local run stores real messages; re-running fetches only new ones |
| **2. Parser** | Classifier, fields, criteria, deadlines, links, linking, duplicates, `test-parse`, `reparse`; **fixtures from 30+ real (anonymised) messages** | ≥ 90% of fixtures parse to the expected JSON; the rest go to unsorted, never wrong |
| **3. Website MVP** | Google login, onboarding/profile, Telegram widget + HMAC callback, member sync, `my_groups`, subscriptions + RLS, `eligibility.ts` + tests, feed sections **Eligible / Not eligible / Applied / Unsorted**, card detail view, "I applied" (minimal `applications` table), last synced | A signed-in member sees a correctly split feed and can mark drives applied; a non-member can't subscribe or read a group's posts |
| **4. Shortlists** | Excel/CSV/PDF parsing, header + content detection, USN/name matching, Results tab | Sample sheets (various layouts) match the right students; scanned files flagged |
| **5. Tracker** | Application events, auto-updates from shortlists, tracker page with funnel + stuck point | A student's pipeline updates without manual input after a shortlist arrives |
| **6. External groups** | `group_type`, watched batches, external eligibility | 2026 student watching 2026+2027 sees the right external posts |
| **7. Polish** | Sync now, cooldown, mobile UI, dark mode, docs/SETUP.md, screenshots | A friend can deploy their own instance from the docs alone |
| **8. Optional AI** | `ai_fallback.py` behind `ENABLE_AI` | Off by default; on, it only touches unsorted posts |

## 22. Testing

- **Parser:** `worker/tests/fixtures/messages/<name>.txt` + `<name>.expected.json`. A pytest parametrised over all fixtures compares the fields that matter. Add a fixture for every bug found.
- **Shortlists:** generate xlsx/csv/pdf fixtures in tests (openpyxl / reportlab) with fake USNs: header on row 1, header on row 4 under a merged title, no header, two sheets, name-only, USN with spaces.
- **Eligibility:** vitest table tests (every criterion pass/fail/missing, open posts, UG-% conversion, external batches).
- **RLS:** a SQL test script (or pgTAP) that sets `request.jwt.claims` for a member and a non-member and checks what each can read.
- **Telegram widget HMAC:** a unit test with a known token/payload, and a tampered payload that must fail.
- **CI (`ci.yml`):** ruff + pytest, `tsc --noEmit` + vitest + `next build`.

## 23. Edge cases checklist

- [ ] Message with only an attachment (no text) → classify by filename + kind.
- [ ] Album: caption on the 2nd photo, files on others.
- [ ] Edited message extends the deadline.
- [ ] Same drive in 2 groups → one card.
- [ ] "CGPA 7.5 (no rounding off)" / "7.5 and above" / "above 7.5" (treat as ≥).
- [ ] "60% throughout" / "60% or 6.0 CGPA" (prefer CGPA when both are given).
- [ ] "All branches except Civil and Mech" → all departments minus those.
- [ ] "2025 & 2026 batch", "YOP 2026", "'26 passouts".
- [ ] Deadline `05/12` (day-first!) and a deadline with no year near New Year.
- [ ] Shortlist where USN has spaces or lowercase; name in "SURNAME FIRSTNAME" order.
- [ ] Two students with the same name.
- [ ] Student changes USN in profile → re-match (since matching happens at query time).
- [ ] Group becomes a channel / hides members → `members_visible=false`, admin warned.
- [ ] Reader account removed from a group → sync logs an error for that group and keeps the others running.
- [ ] FloodWait from Telegram.
- [ ] Huge file (> 20 MB) → link only.
- [ ] Student not linked to Telegram → can still use groups with `require_membership=false`.

## 24. Costs

| Item | Cost |
|---|---|
| Supabase free tier | ₹0 (pauses after 7 days of inactivity on free tier; the 30-min sync keeps it active) |
| Vercel Hobby | ₹0 |
| GitHub Actions (public repo) | ₹0 |
| Telegram | ₹0 (a spare SIM) |
| AI fallback | ₹0 when off (default) |

## 25. Future ideas

- Telegram bot DMs or a daily email digest: "3 new drives you're eligible for".
- Calendar export (`.ics`) of deadlines and test dates.
- Placement stats per company over the years (from results).
- Multi-college support (one deployment, `college_id` on every table).
- OCR for scanned shortlists (Tesseract in the GitHub Action, no AI).
