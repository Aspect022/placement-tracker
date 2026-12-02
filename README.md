?# Placement Tracker

One website where students see every placement message from their college Telegram groups, already sorted into **"you can apply"** and **"you can't apply"**, with the form links and documents attached.

- A shared **reader** Telegram account syncs the placement groups every 30 minutes (GitHub Actions).
- A **rule-based parser** (no AI, no API keys) pulls out company, role, deadline, links and eligibility criteria. Anything unclear goes to an *Unsorted* section instead of being guessed.
- Students sign in with **Google**, fill in their profile once, link Telegram to prove which groups they're in, and get a feed split into **Eligible**, **Not eligible** and **Applied**.

Stack: Python worker (Telethon) · Supabase (Postgres + RLS, Auth, Storage) · Next.js 15 on Vercel. Everything runs on free tiers.

> **Status:** early development. See [PLAN.md](PLAN.md) for the full design and build phases.
>
> | Phase | State |
> |---|---|
> | 0. Scaffold | done |
> | 1. Read Telegram | done (awaiting first real run) |
> | 2. Parser | not started |
> | 3. Website MVP | not started |

## Repository layout

```
worker/     Python worker: Telegram sync, parser (later), CLI
web/        Next.js website
supabase/   SQL migrations and seed data
docs/       Setup and maintenance guides
```

## Quick start (development)

Needs Python 3.12+ and Node 22.12+.

```powershell
# worker
cd worker
py -3.12 -m venv .venv          # or any Python >= 3.12
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest
python -m placement_tracker --help

# website
cd ..\web
npm install
npm run dev
```

To deploy your own instance (Telegram reader account, Supabase, Google login, Vercel), follow **[docs/SETUP.md](docs/SETUP.md)**.

## Privacy

The code is public; the data is not. Never commit `.env` files, Telegram session strings, exported messages or real shortlists. Test fixtures are anonymised. Placement data is only visible to signed-in students who are verified members of the Telegram group it came from.

## License

[MIT](LICENSE)
