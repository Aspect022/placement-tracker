"""Every fixture message must parse to its expected JSON (only the listed keys are compared).

Fixtures: tests/fixtures/messages/**/<name>.txt + <name>.expected.json
`_input` in the JSON holds posted_at, links, attachments and known_companies.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from placement_tracker.parser import Attachment, parse_message

FIXTURES = Path(__file__).parent / "fixtures" / "messages"
CASES = sorted(FIXTURES.rglob("*.expected.json"))


def run_fixture(expected_path: Path) -> tuple[dict, dict]:
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    inp = expected.pop("_input")
    text = expected_path.with_name(expected_path.name.replace(".expected.json", ".txt")).read_text(
        encoding="utf-8"
    )
    post = parse_message(
        text,
        posted_at=datetime.fromisoformat(inp["posted_at"]),
        links=inp.get("links", []),
        attachments=[Attachment(**a) for a in inp.get("attachments", [])],
        known_companies=inp.get("known_companies"),
    )
    return post.to_dict(), expected


def _norm(key: str, value):
    if key == "departments" and isinstance(value, list):
        return sorted(value)
    return value


@pytest.mark.parametrize("path", CASES, ids=[p.name.removesuffix(".expected.json") for p in CASES])
def test_fixture(path: Path):
    got, expected = run_fixture(path)
    diffs = {
        k: {"expected": v, "got": got.get(k)}
        for k, v in expected.items()
        if _norm(k, got.get(k)) != _norm(k, v)
    }
    assert not diffs, json.dumps(diffs, indent=2, ensure_ascii=False, default=str)


def test_there_are_fixtures():
    assert len(CASES) >= 15
