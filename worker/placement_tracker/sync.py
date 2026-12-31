"""One sync run: fetch new messages per group, merge albums, store files, catch edits.

Guarantees:
  * a group's cursor (last_message_id) only advances after its messages are stored,
    so a crash never skips messages; every write is an idempotent upsert, so re-processing
    after a crash is harmless;
  * one broken group (reader removed, private, ...) doesn't stop the others;
  * a long FloodWait stops the run cleanly, and the next run continues.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from telethon.errors import FloodWaitError

from placement_tracker.config import Settings
from placement_tracker.log import err_name, log
from placement_tracker.models import Group, LogicalMessage, RawMessage
from placement_tracker.telegram import merge_albums, merge_with_stored, message_link, parse_dt

CURSOR_CHECKPOINT_EVERY = 25


class Source(Protocol):
    async def fetch_new(
        self, group: Group, *, limit: int, backfill_since: datetime
    ) -> tuple[list[RawMessage], int]: ...

    async def fetch_window(
        self, group: Group, *, since: datetime, max_id: int
    ) -> list[RawMessage]: ...

    async def download(self, raw: RawMessage) -> bytes: ...


class Store(Protocol):
    def enabled_groups(self) -> list[Group]: ...
    def set_cursor(self, group_id: int, last_message_id: int) -> None: ...
    def mark_group_ok(self, group_id: int) -> None: ...
    def mark_group_error(self, group_id: int, error: str) -> None: ...
    def album_rows(self, group_id: int, grouped_ids: Any) -> dict[int, dict[str, Any]]: ...
    def edited_at_map(self, group_id: int, message_ids: Any) -> dict[int, str | None]: ...
    def upsert_message(self, row: dict[str, Any]) -> None: ...
    def update_message(self, group_id: int, message_id: int, fields: dict[str, Any]) -> None: ...
    def existing_attachment_sources(self, group_id: int, source_ids: Any) -> set[int]: ...
    def insert_attachment(self, row: dict[str, Any]) -> None: ...
    def upload(self, path: str, data: bytes, mime_type: str | None) -> None: ...
    def start_run(self, trigger: str) -> int: ...
    def finish_run(self, run_id: int, fields: dict[str, Any]) -> None: ...


@dataclass
class GroupStats:
    new_messages: int = 0
    edited_messages: int = 0
    new_attachments: int = 0


@dataclass
class RunResult:
    status: str
    groups_ok: int
    groups_failed: int
    totals: GroupStats
    error: str | None = None


# ---------------------------------------------------------------------------
# row builders (pure)
# ---------------------------------------------------------------------------

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def safe_file_name(name: str, max_len: int = 100) -> str:
    cleaned = _UNSAFE.sub("_", name).strip("._") or "file"
    if len(cleaned) <= max_len:
        return cleaned
    stem, dot, ext = cleaned.rpartition(".")
    if dot and len(ext) <= 8:
        return stem[: max_len - len(ext) - 1] + "." + ext
    return cleaned[:max_len]


def storage_path(group_id: int, message_id: int, source_id: int, file_name: str) -> str:
    return f"{group_id}/{message_id}/{source_id}_{safe_file_name(file_name)}"


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def message_row(group: Group, m: LogicalMessage) -> dict[str, Any]:
    return {
        "group_id": group.id,
        "message_id": m.message_id,
        "posted_at": _iso(m.posted_at),
        "edited_at": _iso(m.edited_at),
        "text": m.text,
        "links": [link.as_dict() for link in m.links],
        "media_kind": m.media_kind,
        "link": message_link(group, m.message_id),
        "grouped_id": m.grouped_id,
        "album_message_ids": m.album_message_ids,
        "reply_to_msg_id": m.reply_to_msg_id,
        "parse_status": "pending",
    }


# ---------------------------------------------------------------------------
# per-group sync
# ---------------------------------------------------------------------------


async def _store_attachments(
    source: Source,
    store: Store,
    settings: Settings,
    group: Group,
    m: LogicalMessage,
    already: set[int],
) -> int:
    stored = 0
    for part in m.parts:
        media = part.media
        if media is None or part.id in already:
            continue
        row: dict[str, Any] = {
            "group_id": group.id,
            "message_id": m.message_id,
            "source_message_id": part.id,
            "file_name": media.file_name,
            "mime_type": media.mime_type,
            "size_bytes": media.size_bytes,
            "kind": media.kind,
            "storage_path": None,
            "skipped_reason": None,
        }
        if not media.downloadable:
            row["skipped_reason"] = "video"
        elif media.size_bytes is not None and media.size_bytes > settings.max_attachment_bytes:
            row["skipped_reason"] = "too_large"
        else:
            try:
                data = await source.download(part)
                if len(data) > settings.max_attachment_bytes:
                    row["skipped_reason"] = "too_large"
                else:
                    path = storage_path(group.id, m.message_id, part.id, media.file_name)
                    store.upload(path, data, media.mime_type)
                    row["storage_path"] = path
                    row["size_bytes"] = len(data)
                    stored += 1
            except FloodWaitError:
                raise
            except Exception as e:  # keep the message; the file stays "open in Telegram"
                log.warning(
                    "group=%s msg=%s attachment failed: %s", group.slug, part.id, err_name(e)
                )
                row["skipped_reason"] = "download_failed"
        store.insert_attachment(row)
        already.add(part.id)
    return stored


async def sync_new_messages(
    source: Source, store: Store, settings: Settings, group: Group, now: datetime
) -> GroupStats:
    stats = GroupStats()
    raws, max_seen = await source.fetch_new(
        group,
        limit=settings.max_messages_per_run,
        backfill_since=now - timedelta(days=settings.initial_backfill_days),
    )
    logical = merge_albums(raws)

    # Albums split across runs (cap hit mid-album, or parts still arriving): fold into stored row.
    stored_albums = store.album_rows(group.id, {m.grouped_id for m in logical if m.grouped_id})
    merged: list[LogicalMessage] = []
    for m in logical:
        prior = stored_albums.get(m.grouped_id) if m.grouped_id else None
        merged.append(merge_with_stored(m, prior) if prior else m)

    already = store.existing_attachment_sources(group.id, [p.id for m in merged for p in m.parts])
    cursor = group.last_message_id
    for i, m in enumerate(merged, start=1):
        store.upsert_message(message_row(group, m))
        stats.new_attachments += await _store_attachments(
            source, store, settings, group, m, already
        )
        stats.new_messages += 1
        cursor = max(cursor, m.max_id)
        if i % CURSOR_CHECKPOINT_EVERY == 0:
            store.set_cursor(group.id, cursor)

    # Everything up to max_seen (incl. service messages) is now handled.
    final = max(cursor, max_seen)
    if final > group.last_message_id:
        store.set_cursor(group.id, final)
    return stats


async def recheck_edits(
    source: Source, store: Store, settings: Settings, group: Group, now: datetime
) -> int:
    """Re-read recent stored messages; if Telegram says one was edited later, update it."""
    window = await source.fetch_window(
        group, since=now - timedelta(days=settings.edit_recheck_days), max_id=group.last_message_id
    )
    candidates = [m for m in merge_albums(window) if m.edited_at is not None]
    if not candidates:
        return 0
    stored = store.edited_at_map(group.id, [m.message_id for m in candidates])
    edited = 0
    for m in candidates:
        if m.message_id not in stored:
            continue
        prev = parse_dt(stored[m.message_id])
        if prev is not None and m.edited_at is not None and m.edited_at <= prev:
            continue
        store.update_message(
            group.id,
            m.message_id,
            {
                "text": m.text,
                "links": [link.as_dict() for link in m.links],
                "edited_at": _iso(m.edited_at),
                "parse_status": "pending",
            },
        )
        edited += 1
    return edited


async def sync_group(
    source: Source, store: Store, settings: Settings, group: Group, now: datetime | None = None
) -> GroupStats:
    now = now or datetime.now(UTC)
    # Edits first, using the cursor from before this run (only already-stored messages).
    edited = await recheck_edits(source, store, settings, group, now)
    stats = await sync_new_messages(source, store, settings, group, now)
    stats.edited_messages = edited
    return stats


# ---------------------------------------------------------------------------
# whole run
# ---------------------------------------------------------------------------


async def run_sync(
    source: Source, store: Store, settings: Settings, trigger: str, now: datetime | None = None
) -> RunResult:
    run_id = store.start_run(trigger)
    totals = GroupStats()
    ok = failed = 0
    error: str | None = None
    groups = store.enabled_groups()
    if not groups:
        log.warning("no enabled groups; add one with: python -m placement_tracker add-group")

    for group in groups:
        try:
            s = await sync_group(source, store, settings, group, now)
        except FloodWaitError as e:
            failed += 1
            error = f"FloodWait {e.seconds}s"
            store.mark_group_error(group.id, "FloodWait")
            log.warning("group=%s FloodWait %ss; stopping this run", group.slug, e.seconds)
            break
        except Exception as e:
            failed += 1
            error = err_name(e)
            store.mark_group_error(group.id, err_name(e))
            log.error("group=%s failed: %s", group.slug, err_name(e))
            continue
        ok += 1
        totals.new_messages += s.new_messages
        totals.edited_messages += s.edited_messages
        totals.new_attachments += s.new_attachments
        store.mark_group_ok(group.id)
        log.info(
            "group=%s new=%d edited=%d files=%d",
            group.slug,
            s.new_messages,
            s.edited_messages,
            s.new_attachments,
        )

    if failed == 0:
        status = "ok"
    elif ok == 0:
        status = "failed"
    else:
        status = "partial"
    store.finish_run(
        run_id,
        {
            "status": status,
            "new_messages": totals.new_messages,
            "edited_messages": totals.edited_messages,
            "new_attachments": totals.new_attachments,
            "groups_ok": ok,
            "groups_failed": failed,
            "error": error,
        },
    )
    log.info(
        "run %s: status=%s groups ok=%d failed=%d new=%d edited=%d files=%d",
        run_id,
        status,
        ok,
        failed,
        totals.new_messages,
        totals.edited_messages,
        totals.new_attachments,
    )
    return RunResult(status, ok, failed, totals, error)
