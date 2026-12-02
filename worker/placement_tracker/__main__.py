"""CLI entry point: python -m placement_tracker <command>."""

from __future__ import annotations

import argparse
import sys


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="placement_tracker", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    login = sub.add_parser("login", help="Log in the reader Telegram account and save TG_SESSION")
    login.add_argument(
        "--print",
        dest="print_session",
        action="store_true",
        help="Also print the session string once (to paste into GitHub secrets)",
    )

    sub.add_parser("list-chats", help="List the reader account's groups/channels with their ids")

    add = sub.add_parser("add-group", help="Register a group/channel for syncing")
    add.add_argument("chat_id", help="Telegram id from list-chats (e.g. -1001234567890)")
    add.add_argument("--slug", required=True, help="Short url-safe name, e.g. placement-cell")
    add.add_argument("--type", choices=["college", "external"], default="college")
    add.add_argument(
        "--no-membership-check",
        action="store_true",
        help="Let any signed-in student subscribe (needed for channels that hide members)",
    )

    sync = sub.add_parser(
        "sync", help="Fetch new messages from all enabled groups, then parse them"
    )
    sync.add_argument("--no-parse", action="store_true", help="Only fetch; skip parsing")

    tp = sub.add_parser("test-parse", help="Print the parsed JSON for a message text file")
    tp.add_argument("file", help="Text file with one message (e.g. tests/fixtures/messages/x.txt)")
    tp.add_argument("--posted-at", help="ISO datetime the message was posted (default: now)")
    tp.add_argument("--company", action="append", default=[], help="A known company (repeatable)")

    rp = sub.add_parser("reparse", help="Re-run the parser on stored messages after rules improve")
    rp.add_argument("--since", default="30d", help="How far back, e.g. 30d, 12h (default 30d)")

    ac = sub.add_parser(
        "set-access-code", help="Protect a group whose members can't be listed with a join code"
    )
    ac.add_argument("slug")
    ac.add_argument("--clear", action="store_true", help="Remove the code")

    dd = sub.add_parser("demo-data", help="Load or remove a demo group made of synthetic messages")
    dd.add_argument("action", choices=["load", "remove"])
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from placement_tracker import cli  # imported lazily so --help works without dependencies

    handler = {
        "login": cli.cmd_login,
        "list-chats": cli.cmd_list_chats,
        "add-group": cli.cmd_add_group,
        "sync": cli.cmd_sync,
        "test-parse": cli.cmd_test_parse,
        "reparse": cli.cmd_reparse,
        "set-access-code": cli.cmd_set_access_code,
        "demo-data": cli.cmd_demo_data,
    }[args.command]
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
