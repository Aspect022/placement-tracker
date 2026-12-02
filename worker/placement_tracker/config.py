"""Settings loaded from environment variables (worker/.env locally, Actions secrets in CI)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

WORKER_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = WORKER_DIR / ".env"
ENV_EXAMPLE = WORKER_DIR / ".env.example"


class ConfigError(RuntimeError):
    """A required setting is missing or invalid. Messages name variables, never values."""


def load_env() -> None:
    """Load worker/.env if present. Real environment variables take precedence."""
    if ENV_FILE.exists():
        load_dotenv(ENV_FILE, override=False)


def _str(name: str) -> str:
    return os.environ.get(name, "").strip()


def _int(name: str, default: int) -> int:
    raw = _str(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as e:
        raise ConfigError(f"{name} must be a whole number") from e


def _require(*names: str) -> None:
    missing = [n for n in names if not _str(n)]
    if missing:
        raise ConfigError(
            "Missing settings: "
            + ", ".join(missing)
            + ". Set them in worker/.env (see worker/.env.example) or as Actions secrets."
        )


@dataclass(frozen=True)
class Settings:
    tg_api_id: int
    tg_api_hash: str
    tg_session: str
    supabase_url: str
    supabase_key: str
    storage_bucket: str
    initial_backfill_days: int
    max_messages_per_run: int
    max_attachment_mb: int
    edit_recheck_days: int
    flood_wait_max_seconds: int
    member_sync_hours: int

    @property
    def max_attachment_bytes(self) -> int:
        return self.max_attachment_mb * 1024 * 1024


def get_settings(*, telegram: bool = True, session: bool = True, supabase: bool = True) -> Settings:
    """Read settings, requiring only the groups the calling command needs."""
    load_env()
    required: list[str] = []
    if telegram:
        required += ["TG_API_ID", "TG_API_HASH"]
    if session:
        required += ["TG_SESSION"]
    if supabase:
        required += ["SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"]
    _require(*required)

    return Settings(
        tg_api_id=_int("TG_API_ID", 0),
        tg_api_hash=_str("TG_API_HASH"),
        tg_session=_str("TG_SESSION"),
        supabase_url=_str("SUPABASE_URL"),
        supabase_key=_str("SUPABASE_SERVICE_ROLE_KEY"),
        storage_bucket=_str("STORAGE_BUCKET") or "attachments",
        initial_backfill_days=_int("INITIAL_BACKFILL_DAYS", 14),
        max_messages_per_run=_int("MAX_MESSAGES_PER_RUN", 500),
        max_attachment_mb=_int("MAX_ATTACHMENT_MB", 20),
        edit_recheck_days=_int("EDIT_RECHECK_DAYS", 3),
        flood_wait_max_seconds=_int("FLOOD_WAIT_MAX_SECONDS", 120),
        member_sync_hours=_int("MEMBER_SYNC_HOURS", 6),
    )
