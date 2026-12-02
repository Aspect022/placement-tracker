"""Telegram access via Telethon: client setup, message conversion, album merging, links.

The conversion helpers (`to_raw`, `extract_links`, `media_info`, `merge_albums`, ...) are pure
and unit-tested. `TelethonSource` is the thin network layer used by the sync.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any

from telethon import TelegramClient, utils
from telethon.sessions import StringSession
from telethon.tl.types import (
    Channel,
    Chat,
    MessageEntityTextUrl,
    MessageEntityUrl,
    MessageService,
    ReplyInlineMarkup,
)

from placement_tracker import __version__
from placement_tracker.config import Settings
from placement_tracker.models import ChatInfo, Group, Link, LogicalMessage, MediaInfo, RawMessage

# ---------------------------------------------------------------------------
# client
# ---------------------------------------------------------------------------


def make_client(settings: Settings, session: str | None = None) -> TelegramClient:
    """Always the same device identity, so Telegram sees one stable 'app' for the reader."""
    return TelegramClient(
        StringSession(settings.tg_session if session is None else session),
        settings.tg_api_id,
        settings.tg_api_hash,
        device_model="Placement Tracker worker",
        system_version="1.0",
        app_version=__version__,
        flood_sleep_threshold=settings.flood_wait_max_seconds,
    )


# ---------------------------------------------------------------------------
# chats
# ---------------------------------------------------------------------------


def describe_entity(entity: Any) -> ChatInfo | None:
    """Group/channel facts we store in tg_groups. Returns None for users/bots."""
    marked_id = utils.get_peer_id(entity)
    if isinstance(entity, Channel):
        username = entity.username
        if not username and getattr(entity, "usernames", None):
            active = [u.username for u in entity.usernames if getattr(u, "active", False)]
            username = active[0] if active else None
        return ChatInfo(
            id=marked_id,
            title=entity.title or "",
            chat_kind="channel" if entity.broadcast else "supergroup",
            username=username,
            internal_id=entity.id,
            is_channel=bool(entity.broadcast),
            participants_count=getattr(entity, "participants_count", None),
        )
    if isinstance(entity, Chat):
        return ChatInfo(
            id=marked_id,
            title=entity.title or "",
            chat_kind="group",
            username=None,
            internal_id=None,  # basic groups have no t.me/c/ links
            is_channel=False,
            participants_count=getattr(entity, "participants_count", None),
        )
    return None


def message_link(group: Group, message_id: int) -> str | None:
    """Deep link to a message. Private supergroups/channels work for members only."""
    if group.username:
        return f"https://t.me/{group.username}/{message_id}"
    if group.chat_kind in ("channel", "supergroup") and group.internal_id:
        return f"https://t.me/c/{group.internal_id}/{message_id}"
    return None  # basic groups can't be deep-linked


# ---------------------------------------------------------------------------
# message conversion
# ---------------------------------------------------------------------------

_SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)


def _normalise_url(url: str) -> str:
    url = url.strip()
    return url if _SCHEME.match(url) else f"https://{url}"


def extract_links(message: Any) -> list[Link]:
    """URLs from entities (plain and hidden text links) and inline buttons, deduplicated."""
    links: list[Link] = []
    text = message.message or ""
    entities = message.entities or []
    if text and entities:
        for ent, inner in zip(entities, utils.get_inner_text(text, entities), strict=True):
            if isinstance(ent, MessageEntityUrl):
                links.append(Link(_normalise_url(inner), inner.strip(), "entity"))
            elif isinstance(ent, MessageEntityTextUrl):
                links.append(Link(_normalise_url(ent.url), inner.strip(), "text_url"))

    markup = message.reply_markup
    if isinstance(markup, ReplyInlineMarkup):
        for row in markup.rows:
            for button in row.buttons:
                url = button_url(button)
                if url:
                    links.append(Link(_normalise_url(url), (button.text or "").strip(), "button"))
    return dedupe_links(links)


def button_url(button: Any) -> str | None:
    """URL of an inline button. Telethon >= 1.46 nests it in `button.type`; older layers didn't."""
    url = getattr(button, "url", None) or getattr(getattr(button, "type", None), "url", None)
    return url if isinstance(url, str) and url.strip() else None


def dedupe_links(links: list[Link]) -> list[Link]:
    seen: set[str] = set()
    out: list[Link] = []
    for link in links:
        key = link.url.rstrip("/").lower()
        if key not in seen:
            seen.add(key)
            out.append(link)
    return out


_SHEET_EXT = {".xlsx", ".xls", ".xlsm", ".csv", ".ods"}
_DOC_EXT = {".doc", ".docx", ".odt", ".ppt", ".pptx", ".txt", ".rtf"}
_IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif", ".bmp"}


def classify_file(file_name: str, mime_type: str | None) -> str:
    ext = PurePosixPath(file_name.lower()).suffix
    mime = (mime_type or "").lower()
    if (
        ext in _SHEET_EXT
        or "spreadsheet" in mime
        or mime in ("text/csv", "application/vnd.ms-excel")
    ):
        return "sheet"
    if ext == ".pdf" or mime == "application/pdf":
        return "pdf"
    if (
        ext in _DOC_EXT
        or "wordprocessing" in mime
        or "presentation" in mime
        or mime == "application/msword"
    ):
        return "doc"
    if ext in _IMAGE_EXT or mime.startswith("image/"):
        return "image"
    if mime.startswith("video/"):
        return "video"
    return "other"


def media_info(message: Any) -> tuple[str | None, MediaInfo | None]:
    """(media_kind, attachment). Stickers, voice notes, GIFs and link previews are ignored."""
    if message.media is None or message.web_preview is not None:
        return None, None
    if message.sticker or message.voice or message.video_note or message.gif or message.audio:
        return None, None

    f = message.file
    if message.photo is not None:
        return "photo", MediaInfo(
            kind="image",
            file_name=f"photo_{message.id}.jpg",
            mime_type="image/jpeg",
            size_bytes=f.size if f else None,
            downloadable=True,
        )
    if message.video is not None:
        name = (f.name if f else None) or f"video_{message.id}{(f.ext if f else '') or '.mp4'}"
        return "video", MediaInfo(
            kind="video",
            file_name=name,
            mime_type=f.mime_type if f else None,
            size_bytes=f.size if f else None,
            downloadable=False,
        )
    if message.document is not None and f is not None:
        name = f.name or f"file_{message.id}{f.ext or ''}"
        return "document", MediaInfo(
            kind=classify_file(name, f.mime_type),
            file_name=name,
            mime_type=f.mime_type,
            size_bytes=f.size,
            downloadable=True,
        )
    return "other", None


def to_raw(message: Any) -> RawMessage | None:
    """Convert a Telethon message. Service messages (joins, pins, ...) return None."""
    if isinstance(message, MessageService) or getattr(message, "action", None) is not None:
        return None
    kind, media = media_info(message)
    reply_to = getattr(message.reply_to, "reply_to_msg_id", None) if message.reply_to else None
    return RawMessage(
        id=message.id,
        date=message.date,
        edit_date=message.edit_date,
        text=message.message or "",
        grouped_id=message.grouped_id,
        reply_to_msg_id=reply_to,
        links=extract_links(message),
        media=media,
        media_kind=kind,
        ref=message,
    )


# ---------------------------------------------------------------------------
# albums
# ---------------------------------------------------------------------------


def _join_texts(texts: list[str]) -> str:
    out: list[str] = []
    for t in texts:
        t = t.strip()
        if t and t not in out:
            out.append(t)
    return "\n\n".join(out)


def parse_dt(value: Any) -> datetime | None:
    """Datetime from a DB value (ISO string) or passthrough."""
    if value is None or isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _latest(dates: list[datetime | None]) -> datetime | None:
    present = [d for d in dates if d is not None]
    return max(present) if present else None


def _album_kind(parts: list[RawMessage]) -> str | None:
    kinds = [p.media_kind for p in parts if p.media_kind]
    if len(kinds) > 1:
        return "album"
    return kinds[0] if kinds else None


def merge_albums(messages: list[RawMessage]) -> list[LogicalMessage]:
    """Merge messages sharing a grouped_id into one logical message keyed by the smallest id.

    The caption may sit on any part of the album; all texts, links and files are combined.
    Output is sorted by message_id.
    """
    buckets: dict[tuple[str, int], list[RawMessage]] = {}
    for m in messages:
        key = ("album", m.grouped_id) if m.grouped_id else ("single", m.id)
        buckets.setdefault(key, []).append(m)

    logical: list[LogicalMessage] = []
    for parts in buckets.values():
        parts.sort(key=lambda p: p.id)
        root = parts[0]
        logical.append(
            LogicalMessage(
                message_id=root.id,
                posted_at=root.date,
                edited_at=_latest([p.edit_date for p in parts]),
                text=_join_texts([p.text for p in parts]),
                links=dedupe_links([link for p in parts for link in p.links]),
                media_kind=_album_kind(parts),
                grouped_id=root.grouped_id,
                album_message_ids=[p.id for p in parts] if root.grouped_id else [],
                reply_to_msg_id=next((p.reply_to_msg_id for p in parts if p.reply_to_msg_id), None),
                parts=parts,
            )
        )
    logical.sort(key=lambda m: m.message_id)
    return logical


def merge_with_stored(new: LogicalMessage, stored: dict[str, Any]) -> LogicalMessage:
    """An album split across two sync runs: fold the new parts into the already-stored row."""
    stored_links = [
        Link(d["url"], d.get("text", ""), d.get("source", "entity"))
        for d in stored.get("links") or []
    ]
    ids = sorted(set(stored.get("album_message_ids") or []) | set(new.album_message_ids))
    has_media = bool(stored.get("media_kind") or new.media_kind)
    return LogicalMessage(
        message_id=int(stored["message_id"]),
        posted_at=parse_dt(stored.get("posted_at")) or new.posted_at,
        edited_at=_latest([parse_dt(stored.get("edited_at")), new.edited_at]),
        text=_join_texts([stored.get("text") or "", new.text]),
        links=dedupe_links(stored_links + new.links),
        media_kind="album"
        if len(ids) > 1 and has_media
        else (new.media_kind or stored.get("media_kind")),
        grouped_id=new.grouped_id,
        album_message_ids=ids,
        reply_to_msg_id=stored.get("reply_to_msg_id") or new.reply_to_msg_id,
        parts=new.parts,
    )


# ---------------------------------------------------------------------------
# network layer used by the sync
# ---------------------------------------------------------------------------


class TelethonSource:
    def __init__(self, client: TelegramClient):
        self.client = client

    async def fetch_new(
        self, group: Group, *, limit: int, backfill_since: datetime
    ) -> tuple[list[RawMessage], int]:
        """Messages after the cursor, oldest first. Returns (messages, highest id seen)."""
        entity = await self.client.get_input_entity(group.id)
        kwargs: dict[str, Any] = {"reverse": True, "limit": limit}
        if group.last_message_id:
            kwargs["min_id"] = group.last_message_id
        else:
            kwargs["offset_date"] = backfill_since
        raws: list[RawMessage] = []
        max_seen = group.last_message_id
        async for m in self.client.iter_messages(entity, **kwargs):
            max_seen = max(max_seen, m.id)
            raw = to_raw(m)
            if raw is not None:
                raws.append(raw)
        return raws, max_seen

    async def fetch_window(self, group: Group, *, since: datetime, max_id: int) -> list[RawMessage]:
        """Already-stored messages posted since `since` (to catch edits such as new deadlines)."""
        if max_id <= 0:
            return []
        entity = await self.client.get_input_entity(group.id)
        raws: list[RawMessage] = []
        async for m in self.client.iter_messages(
            entity, reverse=True, offset_date=since, max_id=max_id + 1, limit=2000
        ):
            raw = to_raw(m)
            if raw is not None:
                raws.append(raw)
        return raws

    async def download(self, raw: RawMessage) -> bytes:
        data = await self.client.download_media(raw.ref, file=bytes)
        if not isinstance(data, bytes | bytearray):
            raise RuntimeError("download returned no data")
        return bytes(data)
