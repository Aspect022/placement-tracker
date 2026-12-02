"""Text normalisation shared by the parser rules."""

from __future__ import annotations

import re
import unicodedata

_EMOJI = re.compile(
    "[\U0001f000-\U0001faff\U00002600-\U000027bf\U0001f900-\U0001f9ff\U00002b00-\U00002bff"
    "\U0000fe0f\U0000200d\U000020e3]+"
)
_BULLETS = re.compile(r"^[\s\-•●▪►➢➔→▶✓✔>*•·]+")


def strip_emoji(s: str) -> str:
    return _EMOJI.sub(" ", s)


def normalise(text: str) -> str:
    """Display-independent copy used for matching: NFKC, no emoji/markdown, unified symbols."""
    s = unicodedata.normalize("NFKC", text)
    s = strip_emoji(s)
    s = s.replace("≥", ">=").replace("≤", "<=")
    s = s.replace("–", "-").replace("—", "-").replace("’", "'").replace("‘", "'")
    s = re.sub(r"\*\*|__|`", "", s)
    s = re.sub(r"\bper\s*cent\b|\bpercent(age)?\b", "%", s, flags=re.I)
    lines = [_BULLETS.sub("", ln).strip() for ln in s.splitlines()]
    return "\n".join(re.sub(r"[ \t]+", " ", ln) for ln in lines)


def lines_of(text: str) -> list[str]:
    return [ln for ln in text.splitlines() if ln.strip()]


def clean_value(v: str, max_len: int = 80) -> str:
    v = re.sub(r"\s+", " ", v).strip(" \t:-–|,.*_#")
    return v[:max_len].strip()
