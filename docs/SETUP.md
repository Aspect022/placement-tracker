# Setting up your own Placement Tracker

This guide is written so that someone at another college can fork the repo and deploy it from these steps alone. Sections marked *(later)* are filled in as each build phase lands.

You will create (all free):

| What | Why |
|---|---|
| A **reader** Telegram account (spare SIM) | Reads the placement groups |
| A Telegram **API app** (my.telegram.org) | `api_id` / `api_hash` for the reader |
| A **Supabase** project | Database, login, file storage |
| A **GitHub** repo with Actions secrets | Runs the sync every 30 minutes |
| A Telegram **login bot** | "Log in with Telegram", which also proves which groups a student is in |
| A **Vercel** project | Hosts the website |

Students don't set anything up. They open the website and log in with Telegram.

---

## 1. Reader Telegram account

1. Put a spare SIM in any phone and install Telegram. Create an account on it.
2. With that account, **join every placement group/channel** you want to sync.
3. Turn on **Settings → Privacy and Security → Two-Step Verification** and keep the password safe.

Use a dedicated account, **not** anyone's personal Telegram. The session string created below gives full access to the account.

## 2. Telegram API credentials

1. Open <https://my.telegram.org> and log in **with the reader account's phone number**. The code arrives inside Telegram, not by SMS.
2. Click **API development tools**.
3. Fill in the form (App title: `Placement Tracker`, Short name: `placementtracker`, Platform: `Other`). The URL and description can be left blank.
4. Copy **App api_id** (a number) and **App api_hash** (32 hex characters). You'll need them in step 4.

Never share the `api_hash` or commit it.

## 3. Supabase project

1. Sign up at <https://supabase.com> → **New project**.
   - Region: **South Asia (Mumbai)**, or whichever is closest to your students.
   - Save the database password in a password manager. The app doesn't need it.
2. When the project is ready, open **SQL Editor → New query**. Paste the whole file [`supabase/migrations/0001_telegram_core.sql`](../supabase/migrations/0001_telegram_core.sql) and click **Run**. You should see "Success. No rows returned".
   Run later migrations (`0002_…`, `0003_…`) the same way, in order, when they're added.
3. Check it worked:
   - **Table Editor** lists `tg_groups`, `tg_messages`, `attachments`, `sync_runs`, `app_settings` and `departments`.
   - **Storage** lists a bucket named `attachments` marked **Private**.
4. Open **Project Settings → API Keys** and copy:
   - the **Project URL** (`https://<something>.supabase.co`), found under **Project Settings → Data API** if it isn't on that page;
   - a **secret** key (`sb_secret_…`), or the legacy **`service_role`** key under the "Legacy API keys" tab.

   This key bypasses all security rules. Put it only in `worker/.env`, GitHub secrets and (later) Vercel server env vars. Never put it in anything starting with `NEXT_PUBLIC_`.

## 4. Run the worker locally (Windows PowerShell)

Needs Python 3.12 or newer. Check with `py --list`.

```powershell
cd worker
py -3.12 -m venv .venv                 # if 3.12 is broken on your machine, use py -3.13
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env                           # fill TG_API_ID, TG_API_HASH, SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
```

**Log in the reader account** (one time):

```powershell
python -m placement_tracker login
```

It asks for the reader account's phone number (`+91…`), the login code Telegram sends to that account, and the two-step password. It then writes `TG_SESSION=…` into `worker\.env` itself and doesn't print it.

**Find your groups and add them:**

```powershell
python -m placement_tracker list-chats
```

```
ID               TYPE         MEMBERS  TITLE
-1001234567890   channel          850  Placement Cell Official
-1009876543210   supergroup       420  Placement Updates 2026
```

- `channel`: a broadcast channel. Only admins post, and **the member list is hidden**, so students can't be verified as members unless the reader account is an admin there.
- `supergroup` / `group`: members can be verified.

Add each placement source with a short slug (lowercase, digits, `-`):

```powershell
python -m placement_tracker add-group -1009876543210 --slug placement-updates
python -m placement_tracker add-group -1001234567890 --slug placement-cell --no-membership-check
```

`add-group` checks whether the member list is visible and warns you if it isn't. Use `--no-membership-check` for sources where that's the case. Any signed-in student can then subscribe to that source.

**Sync:**

```powershell
python -m placement_tracker sync
```

The first run fetches the last `INITIAL_BACKFILL_DAYS` (default 14) of messages. Later runs fetch only messages newer than the last one stored. Check **Table Editor → `tg_messages`**, and **`sync_runs`** for the run summary.

## 5. GitHub Actions (scheduled sync)

1. Repo → **Settings → Secrets and variables → Actions → New repository secret**. Add:

   | Secret | Value |
   |---|---|
   | `TG_API_ID` | from step 2 |
   | `TG_API_HASH` | from step 2 |
   | `TG_SESSION` | the `TG_SESSION=` value from `worker\.env` (or run `login --print` once) |
   | `SUPABASE_URL` | from step 3 |
   | `SUPABASE_SERVICE_ROLE_KEY` | from step 3 |

2. Optional tuning under the **Variables** tab: `INITIAL_BACKFILL_DAYS`, `MAX_MESSAGES_PER_RUN`, `MAX_ATTACHMENT_MB`, `EDIT_RECHECK_DAYS`.
3. **Actions → Sync → Run workflow** once, and check that it goes green. After that it runs every 30 minutes by itself.

Notes:
- **Public repos:** Actions logs are public. The worker only logs counts, ids, slugs and error types, never message text, file names or names of people. Keep it that way if you change the code.
- **Private repos** get 2,000 free Actions minutes a month. A sync every 30 minutes uses roughly 1,500–3,000, so on a private repo change the cron to `0 * * * *` (hourly), or make the repo public, where minutes are unlimited.
- GitHub **pauses scheduled workflows after 60 days without repo activity**. Push a commit occasionally, or set up a free external cron (e.g. cron-job.org) that calls the workflow-dispatch API.
- If the sync starts failing with `SessionNotAuthorized`, Telegram ended the reader session. Run `login` again and update the `TG_SESSION` secret.

## 6. Lock down Supabase sign-ups (important)

Students sign in **only** with Telegram. The website creates their account on the server after checking Telegram's signature. Turn off every other way to create an account:

- Supabase → **Authentication → Sign In / Providers**: switch **"Allow new users to sign up"** off. The site's own Telegram flow keeps working, because it uses the admin API.
- Leave other providers (Google, GitHub…) off for this project.

The database refuses group joins from accounts without a verified Telegram id either way. This setting just keeps stray accounts out.

## 7. Telegram login bot and the website

Follow [TELEGRAM.md](TELEGRAM.md) section A (create the bot) and section C (deploy to Vercel, then `/setdomain`).

Vercel environment variables (Project → Settings → Environment Variables). Use the same names as `web/.env.example`:

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | Project URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | anon / publishable key |
| `SUPABASE_SERVICE_ROLE_KEY` | service_role / secret key (server only) |
| `TELEGRAM_BOT_TOKEN` | from @BotFather (server only) |
| `NEXT_PUBLIC_TELEGRAM_BOT_USERNAME` | bot username without `@` |

Never set `DEV_LOGIN` on Vercel. It's ignored in production builds anyway.

## 8. Groups that are channels

Broadcast channels hide their member list, so the site can't check membership. For each channel, either:

- make the reader account a channel **admin with every permission off**, then run `add-group` again (it should say `members visible: yes`); or
- protect it with a join code that only members can see: post a code inside the channel, then run
  ```powershell
  python -m placement_tracker set-access-code <slug>
  ```
  and type the code. It's stored hashed. Students enter it once on the Groups page. Change it with the same command, or remove it with `--clear`.

## 9. Testing locally

```powershell
cd web
Copy-Item .env.example .env.local   # fill the Supabase values; set DEV_LOGIN=1
npm install
npm run dev                         # http://localhost:3000 -> "Sign in as test student"
```

- `python -m placement_tracker demo-data load` adds a **"Demo group (synthetic data)"** built from invented messages, so you can try the feed before real messages sync. Remove it with `demo-data remove`.
- `npm run rls-check` runs the security checks against your Supabase project. It creates two temporary accounts and a test group, checks that a non-member can't read anything, and deletes them again.
