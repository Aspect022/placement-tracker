"""Command implementations for `python -m placement_tracker <command>`."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import re

from placement_tracker.config import ENV_EXAMPLE, ENV_FILE, ConfigError, get_settings
from placement_tracker.log import err_name, log, setup_logging

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")


def _fail(msg: str) -> int:
    print(f"error: {msg}")
    return 1


def _run(coro) -> int:
    try:
        return asyncio.run(coro)
    except ConfigError as e:
        return _fail(str(e))
    except KeyboardInterrupt:
        return _fail("cancelled")


async def _connect_authorized(settings):
    from placement_tracker.telegram import make_client

    client = make_client(settings)
    await client.connect()
    if not await client.is_user_authorized():
        await client.disconnect()
        raise ConfigError(
            "TG_SESSION is not logged in (expired or revoked). "
            "Run `python -m placement_tracker login` again."
        )
    return client


# ---------------------------------------------------------------------------
# login
# ---------------------------------------------------------------------------


def cmd_login(args: argparse.Namespace) -> int:
    return _run(_login(args.print_session))


async def _login(print_session: bool) -> int:
    from placement_tracker.envfile import set_env_value
    from placement_tracker.telegram import make_client

    settings = get_settings(session=False, supabase=False)
    if settings.tg_session:
        answer = input("TG_SESSION is already set. Replace it with a new login? [y/N] ")
        if answer.strip().lower() != "y":
            return _fail("kept the existing session")

    print("Log in with the READER account (the spare-SIM account), not your personal one.")
    client = make_client(settings, session="")
    await client.start(
        phone=lambda: input("Phone number with country code (e.g. +91...): "),
        password=lambda: getpass.getpass("Two-step verification password: "),
    )
    me = await client.get_me()
    if getattr(me, "bot", False):
        await client.disconnect()
        return _fail("that is a bot account; log in with a normal user account")
    session = client.session.save()
    await client.disconnect()

    set_env_value(ENV_FILE, "TG_SESSION", session, template=ENV_EXAMPLE)
    print(f"Logged in as Telegram user id {me.id}. Saved TG_SESSION to worker/.env.")
    if print_session:
        print("\nSession string (full access to the account; paste only into the TG_SESSION")
        print("GitHub Actions secret, then clear your terminal):\n")
        print(session)
    else:
        print("To copy it into GitHub secrets, open worker/.env or re-run with --print.")
    return 0


# ---------------------------------------------------------------------------
# list-chats
# ---------------------------------------------------------------------------


def cmd_list_chats(args: argparse.Namespace) -> int:
    return _run(_list_chats())


async def _list_chats() -> int:
    from placement_tracker.telegram import describe_entity

    settings = get_settings(supabase=False)
    client = await _connect_authorized(settings)
    try:
        rows = []
        async for d in client.iter_dialogs():
            info = describe_entity(d.entity)
            if info is not None:
                rows.append(info)
    finally:
        await client.disconnect()

    if not rows:
        print("The reader account is not in any groups or channels yet.")
        return 0
    print(f"{'ID':<16} {'TYPE':<11} {'MEMBERS':>8}  TITLE")
    for r in rows:
        members = "" if r.participants_count is None else str(r.participants_count)
        print(f"{r.id:<16} {r.chat_kind:<11} {members:>8}  {r.title}")
    print(
        "\nTYPE: 'channel' = broadcast channel (only admins post; member list is hidden),"
        "\n      'supergroup' / 'group' = members can be verified."
        "\nAdd one with: python -m placement_tracker add-group <ID> --slug <short-name>"
    )
    return 0


# ---------------------------------------------------------------------------
# add-group
# ---------------------------------------------------------------------------


def cmd_add_group(args: argparse.Namespace) -> int:
    if not SLUG_RE.match(args.slug):
        return _fail("slug must be 2-49 chars: lowercase letters, digits and '-'")
    try:
        chat_id = int(args.chat_id)
    except ValueError:
        return _fail("chat_id must be the numeric id shown by list-chats")
    return _run(_add_group(chat_id, args.slug, args.type, not args.no_membership_check))


async def _members_visible(client, entity) -> bool:
    from telethon.errors import RPCError

    try:
        await client.get_participants(entity, limit=1)
        return True
    except RPCError:
        return False


async def _add_group(chat_id: int, slug: str, group_type: str, require_membership: bool) -> int:
    from placement_tracker.db import Database
    from placement_tracker.telegram import describe_entity

    settings = get_settings()
    db = Database(settings)
    client = await _connect_authorized(settings)
    try:
        await client.get_dialogs()  # fills the entity cache (StringSession starts empty)
        try:
            entity = await client.get_entity(chat_id)
        except ValueError:
            return _fail("the reader account isn't in that chat (check the id with list-chats)")
        info = describe_entity(entity)
        if info is None:
            return _fail("that id is a user, not a group or channel")
        visible = await _members_visible(client, entity)
    finally:
        await client.disconnect()

    db.upsert_group(
        {
            "id": info.id,
            "slug": slug,
            "title": info.title,
            "group_type": group_type,
            "chat_kind": info.chat_kind,
            "username": info.username,
            "internal_id": info.internal_id,
            "is_channel": info.is_channel,
            "require_membership": require_membership,
            "members_visible": visible,
            "enabled": True,
        }
    )
    print(f"Added '{slug}' ({info.chat_kind}, members visible: {'yes' if visible else 'no'}).")
    if require_membership and not visible:
        print(
            "WARNING: the reader account can't see this chat's member list, so students can't be"
            "\nverified as members and won't be able to join it on the website. Either make the"
            "\nreader account an admin of the chat, or re-run with --no-membership-check to let any"
            "\nsigned-in student subscribe."
        )
    print("Next: python -m placement_tracker sync")
    return 0


# ---------------------------------------------------------------------------
# sync
# ---------------------------------------------------------------------------


def cmd_sync(args: argparse.Namespace) -> int:
    setup_logging()
    return _run(_sync(parse=not args.no_parse))


async def _sync(parse: bool = True) -> int:
    from placement_tracker.db import Database
    from placement_tracker.sync import run_sync
    from placement_tracker.telegram import TelethonSource

    settings = get_settings()
    db = Database(settings)
    trigger = os.environ.get("GITHUB_EVENT_NAME") or "cli"
    try:
        client = await _connect_authorized(settings)
    except ConfigError:
        run_id = db.start_run(trigger)
        db.finish_run(run_id, {"status": "failed", "error": "SessionNotAuthorized"})
        raise
    except Exception as e:
        log.error("could not connect to Telegram: %s", err_name(e))
        run_id = db.start_run(trigger)
        db.finish_run(run_id, {"status": "failed", "error": err_name(e)})
        return 1
    try:
        await client.get_dialogs()  # entity cache for get_input_entity(group id)
        result = await run_sync(TelethonSource(client), db, settings, trigger)
        from placement_tracker.members import sync_members

        try:
            await sync_members(client, db, settings.member_sync_hours)
        except Exception as e:
            log.error("member sync failed: %s", err_name(e))
    finally:
        await client.disconnect()
    if parse:
        from placement_tracker.process import process_pending

        try:
            process_pending(db)
        except Exception as e:  # parsing problems never lose fetched messages
            log.error("parsing step failed: %s", err_name(e))
    return 0 if result.status in ("ok", "partial") else 1


# ---------------------------------------------------------------------------
# test-parse / reparse
# ---------------------------------------------------------------------------


def cmd_test_parse(args: argparse.Namespace) -> int:
    import json
    from datetime import UTC, datetime
    from pathlib import Path

    from placement_tracker.parser import parse_message

    path = Path(args.file)
    if not path.exists():
        return _fail(f"no such file: {path}")
    posted = datetime.fromisoformat(args.posted_at) if args.posted_at else datetime.now(UTC)
    text = path.read_text(encoding="utf-8")
    links = [
        {"url": u if u.startswith("http") else f"https://{u}", "text": u, "source": "entity"}
        for u in re.findall(r"(?:https?://|www\.|forms\.gle/)\S+", text)
    ]
    post = parse_message(text, posted_at=posted, links=links, known_companies=args.company or None)
    print(json.dumps(post.to_dict(), indent=2, ensure_ascii=False, default=str))
    return 0


def _parse_since(value: str):
    from datetime import UTC, datetime, timedelta

    m = re.fullmatch(r"(\d+)([dh])", value.strip())
    if not m:
        raise ConfigError("--since must look like 30d or 12h")
    n, unit = int(m.group(1)), m.group(2)
    return datetime.now(UTC) - (timedelta(days=n) if unit == "d" else timedelta(hours=n))


def cmd_set_access_code(args: argparse.Namespace) -> int:
    from placement_tracker.db import Database

    try:
        db = Database(get_settings(telegram=False, session=False))
    except ConfigError as e:
        return _fail(str(e))
    group = db.group_by_slug(args.slug)
    if group is None:
        return _fail(f"no group with slug '{args.slug}'")
    if args.clear:
        db.set_access_code(int(group["id"]), None)
        print(f"Access code removed for '{args.slug}'.")
        return 0
    code = getpass.getpass("New access code (letters/digits, shown to students in the channel): ")
    if len(code.strip()) < 6:
        return _fail("use at least 6 characters")
    db.set_access_code(int(group["id"]), code)
    print(f"Access code set for '{args.slug}'. Post it inside that channel; it is stored hashed.")
    return 0


DEMO_GROUP_ID = -999000000001
DEMO_SLUG = "demo"


def cmd_demo_data(args: argparse.Namespace) -> int:
    """Load/remove a clearly-labelled demo group built from the SYNTHETIC parser fixtures."""
    import json
    from datetime import UTC, datetime, timedelta
    from pathlib import Path

    from placement_tracker.db import Database
    from placement_tracker.process import process_pending

    setup_logging()
    try:
        db = Database(get_settings(telegram=False, session=False))
    except ConfigError as e:
        return _fail(str(e))

    if args.action == "remove":
        db.delete_group(DEMO_GROUP_ID)
        print("Demo group and everything in it removed.")
        return 0

    db.upsert_group(
        {
            "id": DEMO_GROUP_ID,
            "slug": DEMO_SLUG,
            "title": "Demo group (synthetic data)",
            "group_type": "college",
            "chat_kind": "supergroup",
            "is_channel": False,
            "require_membership": False,
            "members_visible": False,
            "enabled": True,
        }
    )
    fixtures = (
        Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "messages" / "synthetic"
    )
    now = datetime.now(UTC)
    for i, path in enumerate(sorted(fixtures.glob("*.txt")), start=1):
        meta = json.loads(path.with_suffix("").with_suffix(".expected.json").read_text("utf-8"))
        if path.name.startswith("noise"):
            continue
        db.upsert_message(
            {
                "group_id": DEMO_GROUP_ID,
                "message_id": i,
                "posted_at": (now - timedelta(hours=40 - 2 * i)).isoformat(),
                "text": path.read_text(encoding="utf-8"),
                "links": meta["_input"].get("links", []),
                "media_kind": None,
                "link": None,
                "parse_status": "pending",
            }
        )
    process_pending(db)
    print(
        "Demo group loaded. Remove it any time with: python -m placement_tracker demo-data remove"
    )
    return 0


def cmd_reparse(args: argparse.Namespace) -> int:
    setup_logging()
    try:
        since = _parse_since(args.since)
        from placement_tracker.db import Database
        from placement_tracker.process import process_pending

        db = Database(get_settings(telegram=False, session=False))
        n = db.reset_parse_status(since.isoformat())
        log.info("marked %d messages for re-parsing", n)
        process_pending(db, max_messages=max(n, 1))
    except ConfigError as e:
        return _fail(str(e))
    return 0
