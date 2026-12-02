# Setting up your own Placement Tracker

This guide is written so that someone at another college can fork the repo and deploy it from these steps alone. Sections are filled in as each build phase lands.

You will create (all free):

| What | Why |
|---|---|
| A **reader** Telegram account (spare SIM) | Reads the placement groups |
| A Telegram **API app** (my.telegram.org) | `api_id` / `api_hash` for the reader |
| A **Supabase** project | Database, login, file storage |
| A **GitHub** fork with Actions secrets | Runs the sync every 30 minutes |
| A **Google OAuth** client *(Phase 3)* | "Sign in with Google" |
| A Telegram **login bot** *(Phase 3)* | Students prove which groups they're in |
| A **Vercel** project *(Phase 3)* | Hosts the website |

---

## 1. Reader Telegram account

Use a dedicated account on a spare SIM, **not** anyone's personal Telegram. Its session string gives full access to the account. Join every placement group/channel with it.

## 2. Telegram API credentials

_To be completed in Phase 1._

## 3. Supabase project

_To be completed in Phase 1._

## 4. Run the worker locally

_To be completed in Phase 1._

## 5. GitHub Actions (scheduled sync)

_To be completed in Phase 1._
