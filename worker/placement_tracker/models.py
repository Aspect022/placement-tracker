"""Plain data types shared by the Telegram reader, the database layer and the sync."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class Link:
    url: str
    text: str
    source: str  # entity | text_url | button

    def as_dict(self) -> dict[str, str]:
        return {"url": self.url, "text": self.text, "source": self.source}


@dataclass(frozen=True)
class MediaInfo:
    kind: str  # sheet | pdf | doc | image | video | other
    file_name: str
    mime_type: str | None
    size_bytes: int | None
    downloadable: bool  # False for videos (link only, saves storage)


@dataclass
class RawMessage:
    """One Telegram message, reduced to what we store. `ref` keeps the original for downloads."""

    id: int
    date: datetime
    edit_date: datetime | None
    text: str
    grouped_id: int | None
    reply_to_msg_id: int | None
    links: list[Link]
    media: MediaInfo | None
    media_kind: str | None  # photo | document | video | other | None
    ref: Any = field(default=None, repr=False, compare=False)


@dataclass
class LogicalMessage:
    """A message as students see it: an album (several Telegram messages) becomes one."""

    message_id: int
    posted_at: datetime
    edited_at: datetime | None
    text: str
    links: list[Link]
    media_kind: str | None
    grouped_id: int | None
    album_message_ids: list[int]
    reply_to_msg_id: int | None
    parts: list[RawMessage]

    @property
    def max_id(self) -> int:
        return max(p.id for p in self.parts)


@dataclass(frozen=True)
class ChatInfo:
    id: int  # marked peer id (-100... for channels/supergroups)
    title: str
    chat_kind: str  # channel | supergroup | group
    username: str | None
    internal_id: int | None
    is_channel: bool
    participants_count: int | None = None


@dataclass
class Group:
    id: int
    slug: str
    chat_kind: str
    username: str | None
    internal_id: int | None
    last_message_id: int

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Group:
        return cls(
            id=int(row["id"]),
            slug=row["slug"],
            chat_kind=row["chat_kind"],
            username=row.get("username"),
            internal_id=row.get("internal_id"),
            last_message_id=int(row.get("last_message_id") or 0),
        )
