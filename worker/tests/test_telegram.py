from telethon.tl.types import (
    Channel,
    Chat,
    ChatPhotoEmpty,
    InlineButtonTypeUrl,
    KeyboardButton,
    KeyboardButtonRow,
    MessageEntityBold,
    MessageEntityTextUrl,
    MessageEntityUrl,
    MessageReplyHeader,
    ReplyInlineMarkup,
)

from placement_tracker.models import Group
from placement_tracker.telegram import (
    classify_file,
    describe_entity,
    extract_links,
    message_link,
    to_raw,
)
from tests import tg_factory as f


def _url_entity(text: str, url_text: str) -> MessageEntityUrl:
    # Offsets are in UTF-16 code units, like Telegram sends them.
    prefix = text[: text.index(url_text)]
    offset = len(prefix.encode("utf-16-le")) // 2
    return MessageEntityUrl(offset=offset, length=len(url_text.encode("utf-16-le")) // 2)


class TestLinks:
    def test_plain_url_entity_after_emoji(self):
        text = "🚀 Register here: forms.gle/abc123 before Friday"
        m = f.msg(1, text, entities=[_url_entity(text, "forms.gle/abc123")])
        links = extract_links(m)
        assert [(lk.url, lk.source) for lk in links] == [("https://forms.gle/abc123", "entity")]

    def test_hidden_text_link(self):
        text = "Apply now for the role"
        m = f.msg(
            1,
            text,
            entities=[
                MessageEntityBold(offset=0, length=5),
                MessageEntityTextUrl(offset=0, length=9, url="https://example.com/apply"),
            ],
        )
        links = extract_links(m)
        assert len(links) == 1
        assert links[0].url == "https://example.com/apply"
        assert links[0].text == "Apply now"
        assert links[0].source == "text_url"

    def test_inline_buttons_and_dedupe(self):
        text = "Form: https://forms.gle/xyz"
        markup = ReplyInlineMarkup(
            rows=[
                KeyboardButtonRow(
                    buttons=[
                        KeyboardButton(
                            text="Apply", type=InlineButtonTypeUrl(url="https://forms.gle/xyz/")
                        ),
                        KeyboardButton(
                            text="JD",
                            type=InlineButtonTypeUrl(url="https://drive.google.com/file/d/1"),
                        ),
                    ]
                )
            ]
        )
        m = f.msg(
            1, text, entities=[_url_entity(text, "https://forms.gle/xyz")], reply_markup=markup
        )
        urls = [lk.url for lk in extract_links(m)]
        assert urls == ["https://forms.gle/xyz", "https://drive.google.com/file/d/1"]

    def test_no_links(self):
        assert extract_links(f.msg(1, "Venue changed to Hall B")) == []


class TestMedia:
    def test_photo(self):
        raw = to_raw(f.msg(5, "poster", media=f.photo_media(size=200_000)))
        assert raw.media_kind == "photo"
        assert raw.media.kind == "image"
        assert raw.media.file_name == "photo_5.jpg"
        assert raw.media.size_bytes == 200_000
        assert raw.media.downloadable

    def test_excel_document(self):
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        raw = to_raw(f.msg(6, "", media=f.document_media("Shortlist_OA.xlsx", mime)))
        assert raw.media_kind == "document"
        assert raw.media.kind == "sheet"
        assert raw.media.file_name == "Shortlist_OA.xlsx"

    def test_pdf_document(self):
        raw = to_raw(f.msg(7, "", media=f.document_media("JD.pdf", "application/pdf")))
        assert raw.media.kind == "pdf"

    def test_video_is_link_only(self):
        raw = to_raw(f.msg(8, "", media=f.video_media()))
        assert raw.media_kind == "video"
        assert raw.media.downloadable is False

    def test_sticker_ignored(self):
        raw = to_raw(f.msg(9, "", media=f.sticker_media()))
        assert raw.media is None and raw.media_kind is None

    def test_service_message_skipped(self):
        assert to_raw(f.service(10)) is None

    def test_reply_to(self):
        raw = to_raw(f.msg(11, "Deadline extended", reply_to=MessageReplyHeader(reply_to_msg_id=4)))
        assert raw.reply_to_msg_id == 4


def test_classify_file():
    assert classify_file("list.CSV", None) == "sheet"
    assert classify_file("results.xls", None) == "sheet"
    assert classify_file("x", "application/pdf") == "pdf"
    assert classify_file("brochure.pptx", None) == "doc"
    assert classify_file("scan.png", None) == "image"
    assert classify_file("archive.zip", "application/zip") == "other"


class TestChats:
    def _channel(self, *, broadcast: bool, username=None):
        return Channel(
            id=1234567890,
            title="Placement Cell",
            photo=ChatPhotoEmpty(),
            date=f.BASE,
            broadcast=broadcast,
            megagroup=not broadcast,
            username=username,
            access_hash=1,
        )

    def test_broadcast_channel(self):
        info = describe_entity(self._channel(broadcast=True))
        assert info.id == -1001234567890
        assert info.chat_kind == "channel"
        assert info.is_channel is True
        assert info.internal_id == 1234567890

    def test_supergroup(self):
        info = describe_entity(self._channel(broadcast=False, username="cell_public"))
        assert info.chat_kind == "supergroup"
        assert info.username == "cell_public"
        assert info.is_channel is False

    def test_basic_group(self):
        chat = Chat(
            id=555,
            title="Old group",
            photo=ChatPhotoEmpty(),
            participants_count=40,
            date=f.BASE,
            version=1,
        )
        info = describe_entity(chat)
        assert info.id == -555
        assert info.chat_kind == "group"
        assert info.internal_id is None


class TestMessageLink:
    def test_public(self):
        g = Group(
            id=-1001,
            slug="a",
            chat_kind="channel",
            username="pubcell",
            internal_id=1,
            last_message_id=0,
        )
        assert message_link(g, 42) == "https://t.me/pubcell/42"

    def test_private(self):
        g = Group(
            id=-1001234,
            slug="a",
            chat_kind="supergroup",
            username=None,
            internal_id=1234,
            last_message_id=0,
        )
        assert message_link(g, 42) == "https://t.me/c/1234/42"

    def test_basic_group_has_no_link(self):
        g = Group(
            id=-55, slug="a", chat_kind="group", username=None, internal_id=None, last_message_id=0
        )
        assert message_link(g, 42) is None
