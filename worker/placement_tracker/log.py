"""Logging setup.

GitHub Actions logs are public on public repos, so the worker logs ONLY counts, ids, slugs
and error types. Never log message text, file names, sender names or secrets.
"""

from __future__ import annotations

import logging

log = logging.getLogger("placement_tracker")


def setup_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    # Telethon's own INFO logs include peer details; keep them quiet.
    logging.getLogger("telethon").setLevel(logging.WARNING)
    for noisy in ("httpx", "httpcore", "hpack"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def err_name(e: BaseException) -> str:
    """Error type only. Exception messages may contain message content or ids of people."""
    return type(e).__name__
