# Telegram setup (one-time)

Two separate Telegram things are needed. Neither is needed by students; only the person running the site does this, once.

| | What it is | Used for | Who owns it |
|---|---|---|---|
| **A. Login bot** | A bot made with @BotFather | The "Log in with Telegram" button on the website. It **never joins any group** and never reads messages. | You (any Telegram account you'll keep) |
| **B. Reader account** | A normal Telegram account on a spare SIM | Reads the placement groups/channels every 30 min | The project (spare SIM) |

---

## Is this really one-time?

| Thing | Done once? | Redo only when… |
|---|---|---|
| Create the login bot | Yes | Never (keep the token safe) |
| `/setdomain` on the bot | Yes | The website's domain changes (e.g. you add a custom domain) |
| Reader account + `api_id` / `api_hash` | Yes | Never |
| `python -m placement_tracker login` (session) | Yes | Telegram logs the reader out (the website/`sync_runs` shows `SessionNotAuthorized`), or someone ends that session in the reader's *Settings → Devices* |
| `add-group` | Once per group | A new placement group/channel is created |

---

## A. Login bot (5 minutes)

1. In Telegram, search **@BotFather** and open it. It has a blue verified tick. Ignore look-alikes.
2. Send `/newbot`.
3. **Name:** anything students will see, e.g. `Placement Tracker`.
4. **Username:** must be unique and end in `bot`, e.g. `placement_tracker_<yourcollege>_bot`.
5. BotFather replies with a **token** that looks like `123456789:AAH...`. Treat it like a password.
6. Put both values in `web\.env.local` yourself (don't paste the token in chats or issues):
   ```
   TELEGRAM_BOT_TOKEN=123456789:AAH...
   NEXT_PUBLIC_TELEGRAM_BOT_USERNAME=placement_tracker_yourcollege_bot
   ```
   Then just tell Claude the **username**. The token is read from the file.
7. **Set the website domain.** Do this after the site is on Vercel (section C):
   - In @BotFather send `/setdomain`, pick your bot, and send the domain **without** `https://`, e.g. `placement-tracker-abc.vercel.app`.
   - A bot has **one** domain. The login button only works on that domain, and **never on `localhost`**.
8. Optional polish: `/setuserpic` (logo), `/setdescription`.

> If the token ever leaks: @BotFather → `/revoke` → pick the bot. Put the new token in `web\.env.local` and in Vercel.

## B. Reader account (15 minutes)

1. **Account:** put the spare SIM in any phone, install Telegram, and sign up.
   - *Settings → Privacy and Security → Two-Step Verification*: turn it on and save the password.
   - *Settings → Privacy and Security → Phone number*: set to **Nobody**.
2. **Join every placement group/channel** with this account. Ask the admins to add it if they're invite-only.
3. **API credentials:**
   - Open <https://my.telegram.org> on a computer and enter the **reader's** phone number (`+91…`). The code arrives **inside Telegram** on the reader phone, not by SMS.
   - Click **API development tools** and fill in App title `Placement Tracker`, Short name `placementtracker`, Platform `Other`. Leave the rest blank.
   - Copy **App api_id** (a number) and **App api_hash** (32 characters).
   - If the page only says "ERROR", that's a known my.telegram.org issue. Try another browser, turn off VPN/ad-blocker, or try again later.
4. Put them in `worker\.env`:
   ```
   TG_API_ID=<the number shown as App api_id>
   TG_API_HASH=<the 32-character App api_hash>
   ```
5. Log the reader in and add the groups (PowerShell, from the project folder):
   ```powershell
   cd D:\Projects\Placement\worker
   .\.venv\Scripts\Activate.ps1
   python -m placement_tracker login          # phone -> code (in Telegram) -> 2FA password
   python -m placement_tracker list-chats     # copy the ID and look at TYPE
   python -m placement_tracker add-group <ID> --slug <short-name>
   python -m placement_tracker sync
   ```
   `login` saves the session into `worker\.env` by itself.
6. **Channels (TYPE = `channel`)** hide their subscriber list, so the site can't verify who's a member. Pick one per channel:
   - **Best:** ask the channel owner to add the reader account as an **admin with every permission switched off** (*Channel → Edit → Administrators → Add Admin*). Then run `add-group` again. It should report `members visible: yes`.
   - **Otherwise:** add it with `--no-membership-check`. The website will then ask students for an **access code** you post inside the channel (set up in the website's admin step).
7. **GitHub secrets** (so the sync runs in the cloud every 30 min): repo → *Settings → Secrets and variables → Actions → New repository secret*. Add `TG_API_ID`, `TG_API_HASH`, `TG_SESSION` (copy the value from `worker\.env`), `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`. Then *Actions → Sync → Run workflow* once.

## C. Website domain for the bot (Vercel, 10 minutes)

1. <https://vercel.com> → sign in with GitHub → **Add New → Project** → import `placement-tracker`.
2. **Root Directory:** `web`. Framework: Next.js (auto-detected).
3. **Environment Variables:** copy every line from `web\.env.local`, including `TELEGRAM_BOT_TOKEN` and `NEXT_PUBLIC_TELEGRAM_BOT_USERNAME`.
4. **Deploy.** Note the domain (e.g. `placement-tracker-abc.vercel.app`), then do step A7 (`/setdomain`) with it.

## What to send Claude

- The bot **username** (not the token; put the token in `web\.env.local`).
- The output of `list-chats` (IDs, TYPE, titles), or just the TYPE of each source.
- 30+ real placement messages (copy-paste is fine). They're anonymised before anything goes into the repo.
