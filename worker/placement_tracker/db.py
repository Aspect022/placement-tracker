"""Supabase access for the worker (service role: bypasses RLS, server-side only)."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import UTC, datetime, timedelta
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

    # --- parsing ------------------------------------------------------------
    def pending_messages(self, limit: int) -> list[dict[str, Any]]:
        res = (
            self.client.table("tg_messages")
            .select("group_id,message_id,posted_at,text,links,reply_to_msg_id")
            .eq("parse_status", "pending")
            .order("posted_at")
            .limit(limit)
            .execute()
        )
        return res.data

    def attachments_for(self, keys: list[tuple[int, int]]) -> dict[tuple[int, int], list[dict]]:
        by_group: dict[int, list[int]] = {}
        for gid, mid in keys:
            by_group.setdefault(gid, []).append(mid)
        out: dict[tuple[int, int], list[dict]] = {}
        for gid, mids in by_group.items():
            for batch in _chunks(mids):
                res = (
                    self.client.table("attachments")
                    .select("group_id,message_id,file_name,kind")
                    .eq("group_id", gid)
                    .in_("message_id", batch)
                    .execute()
                )
                for r in res.data:
                    out.setdefault((int(r["group_id"]), int(r["message_id"])), []).append(r)
        return out

    def known_companies(self) -> list[str]:
        since = datetime.now(UTC).replace(microsecond=0) - timedelta(days=365)
        res = (
            self.client.table("posts")
            .select("company")
            .not_.is_("company", "null")
            .gte("posted_at", since.isoformat())
            .limit(5000)
            .execute()
        )
        return sorted({r["company"] for r in res.data if r["company"]})

    def recent_opportunities(self, since_iso: str) -> list[dict[str, Any]]:
        res = (
            self.client.table("posts")
            .select("id,group_id,message_id,company,role,posted_at,links,duplicate_of")
            .eq("kind", "opportunity")
            .gte("posted_at", since_iso)
            .limit(5000)
            .execute()
        )
        return res.data

    def post_id_for(self, group_id: int, message_id: int) -> int | None:
        res = (
            self.client.table("posts")
            .select("id")
            .eq("group_id", group_id)
            .eq("message_id", message_id)
            .limit(1)
            .execute()
        )
        return int(res.data[0]["id"]) if res.data else None

    def upsert_post(self, row: dict[str, Any]) -> int:
        res = self.client.table("posts").upsert(row, on_conflict="group_id,message_id").execute()
        return int(res.data[0]["id"])

    def delete_post(self, group_id: int, message_id: int) -> None:
        self.client.table("posts").delete().eq("group_id", group_id).eq(
            "message_id", message_id
        ).execute()

    def extend_deadline(self, post_id: int, deadline_iso: str) -> None:
        """Move a drive's deadline later (never earlier) when an update extends it."""
        self.client.table("posts").update({"deadline": deadline_iso}).eq("id", post_id).or_(
            f"deadline.is.null,deadline.lt.{deadline_iso}"
        ).execute()

    def set_parse_status(self, group_id: int, message_id: int, status: str) -> None:
        self.update_message(group_id, message_id, {"parse_status": status})

    def reset_parse_status(self, since_iso: str) -> int:
        res = (
            self.client.table("tg_messages")
            .update({"parse_status": "pending"})
            .gte("posted_at", since_iso)
            .execute()
        )
        return len(res.data)

    def departments(self) -> dict[str, tuple[str, list[str]]]:
        res = self.client.table("departments").select("code,name,aliases").execute()
        return {r["code"]: (r["name"], list(r["aliases"] or [])) for r in res.data}

    # --- members & access -----------------------------------------------------
    def groups_needing_member_sync(self, hours: int) -> list[dict[str, Any]]:
        cutoff = datetime.now(UTC) - timedelta(hours=hours)
        res = (
            self.client.table("tg_groups")
            .select("id,slug,members_synced_at")
            .eq("enabled", True)
            .eq("require_membership", True)
            .or_(f"members_synced_at.is.null,members_synced_at.lt.{cutoff.isoformat()}")
            .execute()
        )
        return res.data

    def replace_group_members(self, group_id: int, member_ids: list[int]) -> int:
        res = self.client.rpc(
            "replace_group_members", {"gid": group_id, "member_ids": member_ids}
        ).execute()
        return int(res.data or 0)

    def set_members_visible(self, group_id: int, visible: bool) -> None:
        self.client.table("tg_groups").update(
            {"members_visible": visible, "members_synced_at": now_iso()}
        ).eq("id", group_id).execute()

    def group_by_slug(self, slug: str) -> dict[str, Any] | None:
        res = self.client.table("tg_groups").select("*").eq("slug", slug).limit(1).execute()
        return res.data[0] if res.data else None

    def set_access_code(self, group_id: int, code: str | None) -> None:
        self.client.rpc("set_group_access_code", {"gid": group_id, "code": code}).execute()

    def delete_group(self, group_id: int) -> None:
        self.client.table("tg_groups").delete().eq("id", group_id).execute()

    # --- sync runs ----------------------------------------------------------
    def start_run(self, trigger: str) -> int:
        res = self.client.table("sync_runs").insert({"trigger": trigger}).execute()
        return int(res.data[0]["id"])

    def finish_run(self, run_id: int, fields: dict[str, Any]) -> None:
        self.client.table("sync_runs").update({**fields, "finished_at": now_iso()}).eq(
            "id", run_id
        ).execute()
