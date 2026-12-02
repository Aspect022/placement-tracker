# How the message parser works

The parser runs on rules only (no AI and no API keys). It lives in `worker/placement_tracker/parser/` and is a pure function:
`parse_message(text, posted_at, links, attachments, known_companies) -> ParsedPost`.

**Rule of thumb:** if a rule isn't sure, it leaves the field empty. An empty criterion means "not mentioned" and never counts against a student. If the kind of message is unclear, the post goes to **Unsorted** instead of being guessed.

## Steps

| Step | File | What it does |
|---|---|---|
| Normalise | `text.py` | Strips emoji, markdown and bullets; maps `≥`, `percent` and similar to one form |
| Classify | `classify.py` | Scores keywords for opportunity / result / update / announcement. A tie or a low score goes to `unsorted`. Short "ok/thanks" chatter is `noise` and isn't shown |
| Fields | `fields.py` | Company (labels like `Company:`, "X is hiring", "internship at X", "X campus drive", then known companies, then a short Title-Case first line), role, CTC/stipend, location |
| Criteria | `criteria.py` | CGPA, 10th/12th/UG %, backlogs, batches, departments, gender, diploma, plus "other" lines such as bonds |
| Deadline | `dates.py` | Only on deadline-like lines ("last date", "apply by", "open till"…). Dates are read day-first, in IST and preferring the future. With no time given, the deadline is 23:59 |
| Links | `links.py` | Labels each URL: Google Form → "Apply (Google Form)", Drive → "Document", job portals → "Apply" |
| Linking | `../linking.py` | Attaches updates/results to their drive: a reply-to first, otherwise the same company within 60 days. Marks the same drive posted in two groups as a duplicate |

Departments and their aliases come from the `departments` table, which you can edit in Supabase. Aliases written in CAPS with up to 4 letters (`IS`, `ME`, `IT`) match only in capitals, so ordinary words never count. Departments are only read on eligibility lines ("Eligible branches: …" or lines under an "Eligibility" heading), so a company called "ECE Solutions" doesn't trip it.

## Improving the rules

1. Save the problem message as `worker/tests/fixtures/messages/<name>.txt`, **anonymised** (fake names, USNs and phone numbers).
2. Write `<name>.expected.json` with only the fields you care about, plus `_input`:
   ```json
   {"_input": {"posted_at": "2026-12-01T10:00:00+05:30", "links": [], "attachments": [],
               "known_companies": []},
    "kind": "opportunity", "company": "Acme", "min_cgpa": 7.0}
   ```
3. Check it quickly with `python -m placement_tracker test-parse tests\fixtures\messages\<name>.txt --posted-at 2026-12-01T10:00:00+05:30`.
4. Change the rules until `pytest` passes, then run `python -m placement_tracker reparse --since 30d` so stored messages pick up the improvement.

The fixtures in `fixtures/messages/synthetic/` are invented. Real (anonymised) messages from the groups go directly in `fixtures/messages/` and take priority.
