import pytest

from placement_tracker import config
from placement_tracker.config import ConfigError, get_settings
from placement_tracker.envfile import set_env_value

ALL_VARS = [
    "TG_API_ID",
    "TG_API_HASH",
    "TG_SESSION",
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "MAX_MESSAGES_PER_RUN",
]


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path):
    for v in ALL_VARS:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(config, "ENV_FILE", tmp_path / "missing.env")


def test_missing_settings_named_not_valued(monkeypatch):
    monkeypatch.setenv("TG_API_HASH", "super-secret-hash")
    with pytest.raises(ConfigError) as e:
        get_settings()
    msg = str(e.value)
    assert "TG_API_ID" in msg and "TG_SESSION" in msg and "SUPABASE_URL" in msg
    assert "super-secret-hash" not in msg
    assert "TG_API_HASH" not in msg


def test_only_needed_groups_required(monkeypatch):
    monkeypatch.setenv("TG_API_ID", "123")
    monkeypatch.setenv("TG_API_HASH", "abc")
    s = get_settings(session=False, supabase=False)
    assert s.tg_api_id == 123
    assert s.max_messages_per_run == 500


def test_bad_number(monkeypatch):
    monkeypatch.setenv("TG_API_ID", "abc")
    monkeypatch.setenv("TG_API_HASH", "abc")
    with pytest.raises(ConfigError, match="TG_API_ID"):
        get_settings(session=False, supabase=False)


def test_set_env_value_replaces_and_appends(tmp_path):
    template = tmp_path / ".env.example"
    template.write_text("# comment\nTG_API_ID=\nTG_SESSION=\nOTHER=1\n", encoding="utf-8")
    env = tmp_path / ".env"
    set_env_value(env, "TG_SESSION", "abc", template=template)
    assert env.read_text(encoding="utf-8") == "# comment\nTG_API_ID=\nTG_SESSION=abc\nOTHER=1\n"
    set_env_value(env, "TG_SESSION", "def")
    set_env_value(env, "NEW_KEY", "1")
    lines = env.read_text(encoding="utf-8").splitlines()
    assert lines.count("TG_SESSION=def") == 1 and "NEW_KEY=1" in lines
