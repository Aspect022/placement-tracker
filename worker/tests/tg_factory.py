"""Build real Telethon message objects for tests (no network). All data is fake."""

from __future__ import annotations

from datetime import UTC, datetime

from telethon.tl.patched import Message, MessageService
from telethon.tl.types import (
    Document,
    DocumentAttributeFilename,
    DocumentAttributeSticker,
    DocumentAttributeVideo,
    InputStickerSetEmpty,
    MessageActionPinMessage,
    MessageMediaDocument,
    MessageMediaPhoto,
    PeerChannel,
    Photo,
    PhotoSize,
)

PEER = PeerChannel(1234567890)
BASE = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def msg(id: int, text: str = "", *, date=BASE, **kw) -> Message:
    return Message(id=id, peer_id=PEER, date=date, message=text, **kw)


def service(id: int) -> MessageService:
    return MessageService(id=id, peer_id=PEER, date=BASE, action=MessageActionPinMessage())


def photo_media(size: int = 120_000) -> MessageMediaPhoto:
    return MessageMediaPhoto(
        photo=Photo(
            id=1,
            access_hash=1,
            file_reference=b"",
            date=BASE,
            sizes=[PhotoSize(type="y", w=1280, h=720, size=size)],
            dc_id=1,
        )
    )


def document_media(name: str, mime: str, size: int = 50_000, attrs=None) -> MessageMediaDocument:
    return MessageMediaDocument(
        document=Document(
            id=2,
            access_hash=2,
            file_reference=b"",
            date=BASE,
            mime_type=mime,
            size=size,
            dc_id=1,
            attributes=attrs if attrs is not None else [DocumentAttributeFilename(file_name=name)],
        )
    )


def sticker_media() -> MessageMediaDocument:
    return document_media(
        "sticker.webp",
        "image/webp",
        attrs=[DocumentAttributeSticker(alt="x", stickerset=InputStickerSetEmpty())],
    )


def video_media(size: int = 5_000_000) -> MessageMediaDocument:
    return document_media(
        "clip.mp4",
        "video/mp4",
        size=size,
        attrs=[
            DocumentAttributeVideo(duration=10, w=640, h=360),
            DocumentAttributeFilename(file_name="clip.mp4"),
        ],
    )
