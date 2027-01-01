?# Placement Tracker

One website where students see every placement message from their college Telegram groups, already sorted into **"you can apply"** and **"you can't apply"**, with the form links and documents attached.

[![Watch the demo](docs/cover.webp)](https://github.com/Aspect022/placement-tracker/releases/tag/demo-video)

![Home page: each drive shows whether the student is eligible, and why](docs/images/home.png)

- A shared **reader** Telegram account syncs the placement groups every 30 minutes (GitHub Actions).
- A **rule-based parser** (no AI, no API keys) pulls out company, role, deadline, links and eligibility criteria. Anything unclear goes to an *Unsorted* section instead of being guessed.
- Students **log in with Telegram** (which also proves which groups they're in), fill in their profile once, and get a feed split into **Eligible**, **Not eligible** and **Applied**, each with the exact reason ("Needs CGPA 8 or more (you: 7.6)").

Stack: Python worker (Telethon) · Supabase (Postgres + RLS, Auth, Storage) · Next.js 15 on Vercel. Everything runs on free tiers.

> **Status:** early development. See [PLAN.md](PLAN.md) for the full design and build phases.
>
> | Phase | State |
> |---|---|
> | 0. Scaffold | done |
> | 1. Read Telegram | done (awaiting first real run) |
> | 2. Parser | done on synthetic fixtures; tuning on real messages next |
> | 3. Website MVP | done (Telegram login, profile, groups, feed, applied list) |
> | 4. Shortlists from Excel and PDF | next |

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
