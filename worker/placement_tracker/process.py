"""Parse stored raw messages into posts (runs after each sync, and by `reparse`)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Protocol

from placement_tracker.linking import find_duplicate, find_parent
from placement_tracker.log import err_name, log
from placement_tracker.parser import Attachment, parse_message
from placement_tracker.parser.departments import DepartmentMatcher, build_matcher
from placement_tracker.telegram import parse_dt

BATCH = 200


class PostStore(Protocol):
    def pending_messages(self, limit: int) -> list[dict[str, Any]]: ...
    def attachments_for(self, keys: list[tuple[int, int]]) -> dict[tuple[int, int], list[dict]]: ...
    def known_companies(self) -> list[str]: ...
    def recent_opportunities(self, since_iso: str) -> list[dict[str, Any]]: ...
    def post_id_for(self, group_id: int, message_id: int) -> int | None: ...
    def upsert_post(self, row: dict[str, Any]) -> int: ...
    def delete_post(self, group_id: int, message_id: int) -> None: ...
    def set_parse_status(self, group_id: int, message_id: int, status: str) -> None: ...
    def extend_deadline(self, post_id: int, deadline_iso: str) -> None: ...
    def departments(self) -> dict[str, tuple[str, list[str]]]: ...


@dataclass
class ParseStats:
    parsed: int = 0
    noise: int = 0
    failed: int = 0
    unsorted: int = 0


def _matcher(store: PostStore) -> DepartmentMatcher:
    try:
        depts = store.departments()
    except Exception as e:  # fall back to built-in defaults
        log.warning("could not load departments: %s", err_name(e))
        depts = {}
    return build_matcher(depts or None)


def process_pending(store: PostStore, *, max_messages: int = 2000) -> ParseStats:
    stats = ParseStats()
    matcher = _matcher(store)
    known = store.known_companies()
    done = 0
    while done < max_messages:
        rows = store.pending_messages(min(BATCH, max_messages - done))
        if not rows:
            break
        rows.sort(key=lambda r: r["posted_at"])
        keys = [(int(r["group_id"]), int(r["message_id"])) for r in rows]
        files = store.attachments_for(keys)
        earliest = min(parse_dt(r["posted_at"]) for r in rows)
        opportunities = store.recent_opportunities((earliest - timedelta(days=61)).isoformat())

        for r in rows:
            done += 1
            gid, mid = int(r["group_id"]), int(r["message_id"])
            try:
                _process_one(
                    store, r, files.get((gid, mid), []), known, opportunities, matcher, stats
                )
            except Exception as e:
                stats.failed += 1
                log.error("parse failed group=%s msg=%s: %s", gid, mid, err_name(e))
                store.set_parse_status(gid, mid, "failed")
    log.info(
        "parsed=%d unsorted=%d noise=%d failed=%d",
        stats.parsed,
        stats.unsorted,
        stats.noise,
        stats.failed,
    )
    return stats


def _process_one(store, r, files, known, opportunities, matcher, stats: ParseStats) -> None:
    gid, mid = int(r["group_id"]), int(r["message_id"])
    posted_at = parse_dt(r["posted_at"])
    attachments = [
        Attachment(file_name=a.get("file_name") or "", kind=a.get("kind") or "other") for a in files
    ]
    post = parse_message(
        r.get("text") or "",
        posted_at=posted_at,
        links=r.get("links") or [],
        attachments=attachments,
        known_companies=known,
        matcher=matcher,
    )
    if post.kind == "noise":
        store.delete_post(gid, mid)
        store.set_parse_status(gid, mid, "skipped")
        stats.noise += 1
        return

    row = post.to_dict()
    row.update({"group_id": gid, "message_id": mid, "posted_at": posted_at.isoformat()})
    existing_id = store.post_id_for(gid, mid)

    reply_parent = None
    if r.get("reply_to_msg_id"):
        reply_parent = store.post_id_for(gid, int(r["reply_to_msg_id"]))
    if post.kind in ("update", "result"):
        row["parent_post_id"] = find_parent(
            group_id=gid,
            company=post.company,
            posted_at=posted_at,
            reply_parent_id=reply_parent,
            opportunities=opportunities,
        )
    else:
        row["parent_post_id"] = None
    if post.kind == "opportunity":
        row["duplicate_of"] = find_duplicate(
            post_id=existing_id,
            group_id=gid,
            company=post.company,
            role=post.role,
            posted_at=posted_at,
            links=post.links,
            opportunities=opportunities,
        )
    else:
        row["duplicate_of"] = None

    post_id = store.upsert_post(row)
    if post.kind == "update" and row["parent_post_id"] and post.deadline:
        # "Deadline extended till 8 Dec": the drive card should show the new date.
        store.extend_deadline(int(row["parent_post_id"]), post.deadline.isoformat())
    store.set_parse_status(gid, mid, "parsed")
    stats.parsed += 1
    if post.kind == "unsorted":
        stats.unsorted += 1
    if post.kind == "opportunity":
        opportunities.append({**row, "id": post_id})
        if post.company and post.company not in known:
            known.append(post.company)
