"""Command implementations (filled in Phase 1)."""

from __future__ import annotations

import argparse


def _todo(name: str) -> int:
    print(f"'{name}' is not implemented yet (Phase 1).")
    return 2


def cmd_login(args: argparse.Namespace) -> int:
    return _todo("login")


def cmd_list_chats(args: argparse.Namespace) -> int:
    return _todo("list-chats")


def cmd_add_group(args: argparse.Namespace) -> int:
    return _todo("add-group")


def cmd_sync(args: argparse.Namespace) -> int:
    return _todo("sync")
