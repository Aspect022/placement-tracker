"""Sync behaviour against an in-memory store and a fake Telegram source (no network)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import partial

import pytest
from telethon.errors import FloodWaitError

from placement_tracker import sync
from placement_tracker.config import Settings
from placement_tracker.models import Group, Link, MediaInfo, RawMessage
from placement_tracker.sync import safe_file_name, storage_path, sync_group
from placement_tracker.telegram import merge_albums

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
# The fixtures have fixed dates, so the clock must be fixed too.
run_sync = partial(sync.run_sync, now=NOW)
GID = -1001234567890


def settings(**kw) -> Settings:
    base = dict(
        tg_api_id=1,
        tg_api_hash="x",
        tg_session="x",
        supabase_url="x",
        supabase_key="x",
        storage_bucket="attachments",
        initial_backfill_days=14,
        max_messages_per_run=500,
        max_attachment_mb=20,
        edit_recheck_days=3,
        flood_wait_max_seconds=60,
        member_sync_hours=6,
    )
    base.update(kw)
    return Settings(**base)


def raw(id, text="", *, minutes=0, grouped_id=None, media=None, edit=None, links=()):
    return RawMessage(
        id=id,
        date=NOW - timedelta(hours=2) + timedelta(minutes=minutes),
        edit_date=edit,
        text=text,
        grouped_id=grouped_id,
        reply_to_msg_id=None,
        links=list(links),
        media=media,
        media_kind=None if media is None else ("photo" if media.kind == "image" else "document"),
    )


def photo(size=100_000, name="photo.jpg"):
    return MediaInfo("image", name, "image/jpeg", size, True)


class FakeSource:
    """Holds a channel's full history; honours min_id / limit like iter_messages(reverse=True)."""

    def __init__(self, history: list[RawMessage], service_ids=()):
        self.history = sorted(history, key=lambda m: m.id)
        self.service_ids = set(service_ids)
        self.fail_download: set[int] = set()
        self.raise_on_fetch: dict[int, Exception] = {}

    async def fetch_new(self, group, *, limit, backfill_since):
        if group.id in self.raise_on_fetch:
            raise self.raise_on_fetch[group.id]
        all_ids = sorted({m.id for m in self.history} | self.service_ids)
        if group.last_message_id:
            ids = [i for i in all_ids if i > group.last_message_id]
        else:
            by_id = {m.id: m for m in self.history}
            ids = [i for i in all_ids if i in self.service_ids or by_id[i].date >= backfill_since]
        ids = ids[:limit]
        msgs = [m for m in self.history if m.id in ids]
        return msgs, max([group.last_message_id, *ids])

    async def fetch_window(self, group, *, since, max_id):
        return [m for m in self.history if m.date >= since and m.id <= max_id]

    async def download(self, r):
        if r.id in self.fail_download:
            raise ConnectionError("boom")
        return b"x" * (r.media.size_bytes or 1)


class FakeStore:
    def __init__(self, groups: list[Group]):
        self.groups = {g.id: g for g in groups}
        self.messages: dict[tuple[int, int], dict] = {}
        self.attachments: dict[tuple[int, int], dict] = {}
        self.files: dict[str, bytes] = {}
        self.errors: dict[int, str | None] = {}
        self.runs: dict[int, dict] = {}

    def enabled_groups(self):
        return [Group(**vars(g)) for g in self.groups.values()]

    def set_cursor(self, group_id, last_message_id):
        g = self.groups[group_id]
        g.last_message_id = max(g.last_message_id, last_message_id)

    def mark_group_ok(self, group_id):
        self.errors[group_id] = None

    def mark_group_error(self, group_id, error):
        self.errors[group_id] = error

    def album_rows(self, group_id, grouped_ids):
        return {
            r["grouped_id"]: r
            for (g, _), r in self.messages.items()
            if g == group_id and r["grouped_id"] in set(grouped_ids)
        }

    def edited_at_map(self, group_id, ids):
        ids = set(ids)
        return {
            m: r["edited_at"] for (g, m), r in self.messages.items() if g == group_id and m in ids
        }

    def upsert_message(self, row):
        self.messages[(row["group_id"], row["message_id"])] = dict(row)

    def update_message(self, group_id, message_id, fields):
        self.messages[(group_id, message_id)].update(fields)

    def existing_attachment_sources(self, group_id, ids):
        ids = set(ids)
        return {s for (g, s) in self.attachments if g == group_id and s in ids}

    def insert_attachment(self, row):
        self.attachments.setdefault((row["group_id"], row["source_message_id"]), dict(row))

    def upload(self, path, data, mime_type):
        self.files[path] = data

    def start_run(self, trigger):
        rid = len(self.runs) + 1
        self.runs[rid] = {"trigger": trigger}
        return rid

    def finish_run(self, run_id, fields):
        self.runs[run_id].update(fields)


def group(last=0, gid=GID, slug="cell"):
    return Group(
        id=gid,
        slug=slug,
        chat_kind="supergroup",
        username=None,
        internal_id=1234567890,
        last_message_id=last,
    )


# ---------------------------------------------------------------------------


async def test_first_run_backfills_then_only_new_messages():
    src = FakeSource([raw(1, "old drive"), raw(2, "Acme hiring", minutes=1)])
    store = FakeStore([group()])
    await run_sync(src, store, settings(), "cli")
    assert set(store.messages) == {(GID, 1), (GID, 2)}
    assert store.groups[GID].last_message_id == 2
    assert store.messages[(GID, 2)]["link"] == "https://t.me/c/1234567890/2"

    # a new message arrives; the next run only fetches it
    src.history.append(raw(3, "Beta Corp drive", minutes=5))
    store.messages[(GID, 1)]["text"] = "untouched marker"
    res = await run_sync(src, store, settings(), "schedule")
    assert res.totals.new_messages == 1
    assert store.messages[(GID, 1)]["text"] == "untouched marker"
    assert store.groups[GID].last_message_id == 3


async def test_backfill_window_respected():
    old = raw(1, "ancient")
    old.date = NOW - timedelta(days=40)
    src = FakeSource([old, raw(2, "recent")])
    store = FakeStore([group()])
    await sync_group(src, store, settings(), store.enabled_groups()[0], now=NOW)
    assert set(store.messages) == {(GID, 2)}


async def test_service_messages_advance_cursor():
    src = FakeSource([raw(1, "a")], service_ids=[2, 3])
    store = FakeStore([group()])
    await run_sync(src, store, settings(), "cli")
    assert store.groups[GID].last_message_id == 3
    assert set(store.messages) == {(GID, 1)}


async def test_message_cap_continues_next_run():
    src = FakeSource([raw(i, f"m{i}", minutes=i) for i in range(1, 8)])
    store = FakeStore([group()])
    s = settings(max_messages_per_run=3)
    await run_sync(src, store, s, "cli")
    assert store.groups[GID].last_message_id == 3
    await run_sync(src, store, s, "cli")
    await run_sync(src, store, s, "cli")
    assert len(store.messages) == 7
    assert store.groups[GID].last_message_id == 7


def test_album_caption_on_second_part():
    parts = [
        raw(10, "", grouped_id=99, media=photo()),
        raw(
            11,
            "Acme Corp drive, register by Friday",
            grouped_id=99,
            media=photo(),
            links=[Link("https://forms.gle/a", "form", "entity")],
        ),
        raw(12, "", grouped_id=99, media=photo()),
        raw(13, "unrelated"),
    ]
    merged = merge_albums(parts)
    assert [m.message_id for m in merged] == [10, 13]
    album = merged[0]
    assert album.text == "Acme Corp drive, register by Friday"
    assert album.album_message_ids == [10, 11, 12]
    assert album.media_kind == "album"
    assert [lk.url for lk in album.links] == ["https://forms.gle/a"]


async def test_album_split_across_runs_is_merged_into_one_row():
    src = FakeSource(
        [
            raw(10, "Drive poster", grouped_id=77, media=photo()),
            raw(11, "", grouped_id=77, media=photo()),
            raw(12, "", grouped_id=77, media=photo()),
        ]
    )
    store = FakeStore([group()])
    s = settings(max_messages_per_run=2)
    await run_sync(src, store, s, "cli")  # sees 10, 11
    await run_sync(src, store, s, "cli")  # sees 12
    assert list(store.messages) == [(GID, 10)]
    row = store.messages[(GID, 10)]
    assert row["album_message_ids"] == [10, 11, 12]
    assert row["text"] == "Drive poster"
    assert {a["message_id"] for a in store.attachments.values()} == {10}
    assert len(store.attachments) == 3


async def test_attachments_uploaded_skipped_and_failed():
    big = MediaInfo("pdf", "huge brochure.pdf", "application/pdf", 50 * 1024 * 1024, True)
    video = MediaInfo("video", "clip.mp4", "video/mp4", 1000, False)
    sheet = MediaInfo("sheet", "OA shortlist (final).xlsx", "application/vnd.ms-excel", 2000, True)
    src = FakeSource(
        [
            raw(1, "poster", media=photo()),
            raw(2, "", media=big),
            raw(3, "", media=video),
            raw(4, "", media=sheet),
            raw(5, "", media=photo(name="p.jpg")),
        ]
    )
    src.fail_download.add(5)
    store = FakeStore([group()])
    res = await run_sync(src, store, settings(), "cli")

    a = {s: r for (_, s), r in store.attachments.items()}
    assert a[1]["storage_path"] == f"{GID}/1/1_photo.jpg"
    assert a[2]["skipped_reason"] == "too_large" and a[2]["storage_path"] is None
    assert a[3]["skipped_reason"] == "video"
    assert a[4]["storage_path"] == f"{GID}/4/4_OA_shortlist_final_.xlsx"
    assert a[5]["skipped_reason"] == "download_failed"
    assert res.totals.new_attachments == 2
    assert res.status == "ok"  # a failed file doesn't fail the group


async def test_rerun_does_not_duplicate_attachments():
    src = FakeSource([raw(1, "poster", media=photo())])
    store = FakeStore([group()])
    await run_sync(src, store, settings(), "cli")
    store.groups[GID].last_message_id = 0  # simulate a crash before the cursor was saved
    res = await run_sync(src, store, settings(), "cli")
    assert len(store.attachments) == 1
    assert res.totals.new_attachments == 0


async def test_edit_recheck_updates_text_and_resets_parse_status():
    m = raw(1, "Deadline 5 Dec")
    src = FakeSource([m])
    store = FakeStore([group()])
    await run_sync(src, store, settings(), "cli")
    store.messages[(GID, 1)]["parse_status"] = "parsed"

    m.text = "Deadline extended to 8 Dec"
    m.edit_date = NOW - timedelta(minutes=30)
    res = await run_sync(src, store, settings(), "cli")
    row = store.messages[(GID, 1)]
    assert row["text"] == "Deadline extended to 8 Dec"
    assert row["parse_status"] == "pending"
    assert res.totals.edited_messages == 1

    # same edit seen again -> no update
    res = await run_sync(src, store, settings(), "cli")
    assert res.totals.edited_messages == 0


async def test_one_broken_group_does_not_stop_others():
    other = -1009999
    src = FakeSource([raw(1, "hello")])
    src.raise_on_fetch[GID] = ValueError("Could not find the input entity for <secret>")
    store = FakeStore([group(), group(gid=other, slug="other")])
    res = await run_sync(src, store, settings(), "cli")
    assert res.status == "partial"
    assert store.errors[GID] == "ValueError"  # error type only, never the message
    assert (other, 1) in store.messages
    assert store.runs[1]["status"] == "partial"


async def test_flood_wait_stops_run_cleanly():
    src = FakeSource([raw(1, "x")])
    src.raise_on_fetch[GID] = FloodWaitError(request=None, capture=900)
    store = FakeStore([group(), group(gid=-1005, slug="b")])
    res = await run_sync(src, store, settings(), "cli")
    assert res.status == "failed"
    assert res.groups_failed == 1 and res.groups_ok == 0  # second group not attempted
    assert store.runs[1]["error"] == "FloodWait 900s"


async def test_no_groups_is_ok():
    res = await run_sync(FakeSource([]), FakeStore([]), settings(), "cli")
    assert res.status == "ok"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("JD.pdf", "JD.pdf"),
        ("Shortlist – Round 1 (OA).xlsx", "Shortlist_Round_1_OA_.xlsx"),
        ("../../etc/passwd", "etc_passwd"),
        ("", "file"),
    ],
)
def test_safe_file_name(name, expected):
    assert safe_file_name(name) == expected


def test_long_file_name_keeps_extension():
    out = safe_file_name("a" * 300 + ".xlsx")
    assert len(out) == 100 and out.endswith(".xlsx")


def test_storage_path():
    assert storage_path(-100123, 5, 6, "a b.pdf") == "-100123/5/6_a_b.pdf"
