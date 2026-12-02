"""Supabase access for the worker (service role: bypasses RLS, server-side only)."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from typing import Any

from supabase import Client, create_client

from placement_tracker.config import Settings
from placement_tracker.models import Group

_CHUNK = 150  # keeps `in.(...)` filters well under URL length limits


def _chunks(values: Iterable[Any], size: int = _CHUNK) -> Iterator[list[Any]]:
    batch: list[Any] = []
    for v in values:
        batch.append(v)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


class Database:
    def __init__(self, settings: Settings, client: Client | None = None):
        self.client = client or create_client(settings.supabase_url, settings.supabase_key)
        self.bucket = settings.storage_bucket

    # --- groups -------------------------------------------------------------
    def enabled_groups(self) -> list[Group]:
        res = self.client.table("tg_groups").select("*").eq("enabled", True).order("id").execute()
        return [Group.from_row(r) for r in res.data]

    def upsert_group(self, row: dict[str, Any]) -> None:
        self.client.table("tg_groups").upsert(row, on_conflict="id").execute()

    def set_cursor(self, group_id: int, last_message_id: int) -> None:
        self.client.table("tg_groups").update(
            {"last_message_id": last_message_id, "last_synced_at": now_iso()}
        ).eq("id", group_id).lt("last_message_id", last_message_id).execute()

    def mark_group_ok(self, group_id: int) -> None:
        self.client.table("tg_groups").update({"last_synced_at": now_iso(), "last_error": None}).eq(
            "id", group_id
        ).execute()

    def mark_group_error(self, group_id: int, error: str) -> None:
        self.client.table("tg_groups").update({"last_error": error}).eq("id", group_id).execute()

    # --- messages -----------------------------------------------------------
    def album_rows(self, group_id: int, grouped_ids: Iterable[int]) -> dict[int, dict[str, Any]]:
        out: dict[int, dict[str, Any]] = {}
        for batch in _chunks(set(grouped_ids)):
            res = (
                self.client.table("tg_messages")
                .select(
                    "message_id,grouped_id,posted_at,edited_at,text,links,media_kind,"
                    "album_message_ids,reply_to_msg_id"
                )
                .eq("group_id", group_id)
                .in_("grouped_id", batch)
                .execute()
            )
            for r in res.data:
                out[int(r["grouped_id"])] = r
        return out

    def edited_at_map(self, group_id: int, message_ids: Iterable[int]) -> dict[int, str | None]:
        out: dict[int, str | None] = {}
        for batch in _chunks(message_ids):
            res = (
                self.client.table("tg_messages")
                .select("message_id,edited_at")
                .eq("group_id", group_id)
                .in_("message_id", batch)
                .execute()
            )
            for r in res.data:
                out[int(r["message_id"])] = r["edited_at"]
        return out

    def upsert_message(self, row: dict[str, Any]) -> None:
        self.client.table("tg_messages").upsert(row, on_conflict="group_id,message_id").execute()

    def update_message(self, group_id: int, message_id: int, fields: dict[str, Any]) -> None:
        self.client.table("tg_messages").update(fields).eq("group_id", group_id).eq(
            "message_id", message_id
        ).execute()

    # --- attachments --------------------------------------------------------
    def existing_attachment_sources(self, group_id: int, source_ids: Iterable[int]) -> set[int]:
        out: set[int] = set()
        for batch in _chunks(source_ids):
            res = (
                self.client.table("attachments")
                .select("source_message_id")
                .eq("group_id", group_id)
                .in_("source_message_id", batch)
                .execute()
            )
            out.update(int(r["source_message_id"]) for r in res.data)
        return out

    def insert_attachment(self, row: dict[str, Any]) -> None:
        self.client.table("attachments").upsert(
            row, on_conflict="group_id,source_message_id", ignore_duplicates=True
        ).execute()

    def upload(self, path: str, data: bytes, mime_type: str | None) -> None:
        self.client.storage.from_(self.bucket).upload(
            path=path,
            file=data,
            file_options={
                "content-type": mime_type or "application/octet-stream",
                "upsert": "true",
            },
        )

    # --- sync runs ----------------------------------------------------------
    def start_run(self, trigger: str) -> int:
        res = self.client.table("sync_runs").insert({"trigger": trigger}).execute()
        return int(res.data[0]["id"])

    def finish_run(self, run_id: int, fields: dict[str, Any]) -> None:
        self.client.table("sync_runs").update({**fields, "finished_at": now_iso()}).eq(
            "id", run_id
        ).execute()
