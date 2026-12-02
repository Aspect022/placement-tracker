"""Attach updates/results to the drive they belong to, and spot the same drive posted twice.

Pure functions over candidate rows (dicts from the `posts` table), so they're easy to test.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from rapidfuzz import fuzz

from placement_tracker.parser.links import is_apply_link
from placement_tracker.telegram import parse_dt

PARENT_WINDOW = timedelta(days=60)
DUPLICATE_WINDOW = timedelta(days=3)


def _same_company(a: str | None, b: str | None, cutoff: int) -> bool:
    return bool(a and b) and fuzz.WRatio(a.lower(), b.lower()) >= cutoff


def find_parent(
    *,
    group_id: int,
    company: str | None,
    posted_at: datetime,
    reply_parent_id: int | None,
    opportunities: list[dict[str, Any]],
) -> int | None:
    """Reply-to is the strongest signal; otherwise the latest matching drive in the last 60 days."""
    if reply_parent_id is not None:
        return reply_parent_id
    if not company:
        return None
    candidates = [
        o
        for o in opportunities
        if _same_company(company, o.get("company"), 85)
        and timedelta(0) <= posted_at - parse_dt(o["posted_at"]) <= PARENT_WINDOW
    ]
    if not candidates:
        return None
    candidates.sort(
        key=lambda o: (o["group_id"] == group_id, parse_dt(o["posted_at"])), reverse=True
    )
    return int(candidates[0]["id"])


def _apply_urls(links: list[dict[str, str]]) -> set[str]:
    return {lk["url"].rstrip("/").lower() for lk in links if is_apply_link(lk["url"])}


def find_duplicate(
    *,
    post_id: int | None,
    group_id: int,
    company: str | None,
    role: str | None,
    posted_at: datetime,
    links: list[dict[str, str]],
    opportunities: list[dict[str, Any]],
) -> int | None:
    """Earliest matching drive: shared apply URL, or same company+role within 3 days."""
    mine = _apply_urls(links)
    matches = []
    for o in opportunities:
        if o.get("id") == post_id or o.get("duplicate_of"):
            continue
        other_at = parse_dt(o["posted_at"])
        if other_at > posted_at:
            continue
        shared_url = bool(mine & _apply_urls(o.get("links") or []))
        close = posted_at - other_at <= DUPLICATE_WINDOW
        same_role = (not role and not o.get("role")) or (
            role and o.get("role") and fuzz.WRatio(role.lower(), o["role"].lower()) >= 90
        )
        if shared_url or (close and _same_company(company, o.get("company"), 90) and same_role):
            matches.append(o)
    if not matches:
        return None
    return int(min(matches, key=lambda o: parse_dt(o["posted_at"]))["id"])
