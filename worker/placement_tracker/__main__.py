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

    sub.add_parser("sync", help="Fetch new messages from all enabled groups")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from placement_tracker import cli  # imported lazily so --help works without dependencies

    handler = {
        "login": cli.cmd_login,
        "list-chats": cli.cmd_list_chats,
        "add-group": cli.cmd_add_group,
        "sync": cli.cmd_sync,
    }[args.command]
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
