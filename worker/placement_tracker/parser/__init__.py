"""Rule-based message parser (no AI). `parse_message()` is a pure function.

Unclear messages become kind='unsorted' instead of being guessed. See docs/PARSER.md.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from placement_tracker.parser.classify import classify
from placement_tracker.parser.criteria import Criteria, parse_criteria
from placement_tracker.parser.dates import parse_deadline
from placement_tracker.parser.departments import DepartmentMatcher, build_matcher
from placement_tracker.parser.fields import (
    parse_company,
    parse_compensation,
    parse_location,
    parse_role,
)
from placement_tracker.parser.links import label_links
from placement_tracker.parser.text import clean_value, normalise, strip_emoji

ROUND_LABELS = [
    (
        re.compile(r"\bfinal(ly)?\s+(select|list|result)|\bselected\b|\boffer", re.I),
        "Final selects",
    ),
    (re.compile(r"\bhr\s*(round|interview)?\b", re.I), "HR round"),
    (
        re.compile(r"\btech(nical)?\s*(round|interview)|interview\s*round\s*\d", re.I),
        "Technical round",
    ),
    (re.compile(r"\bgroup discussion\b|\bgd\b", re.I), "Group discussion"),
    (
        re.compile(
            r"\bonline test\b|\boa\b|\baptitude\b|\bassessment\b|\bcoding (test|round)\b", re.I
        ),
        "Online test",
    ),
]


@dataclass
class Attachment:
    file_name: str
    kind: str


@dataclass
class ParsedPost:
    kind: str
    confidence: float
    company: str | None = None
    role: str | None = None
    title: str = ""
    summary: str = ""
    deadline: datetime | None = None
    compensation: str | None = None
    location: str | None = None
    round_label: str | None = None
    links: list[dict[str, str]] = field(default_factory=list)
    criteria: Criteria = field(default_factory=Criteria)
    parser: str = "rules"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        crit = d.pop("criteria")
        crit["other_criteria"] = "\n".join(crit["other_criteria"]) or None
        d.update(crit)
        d["deadline"] = self.deadline.isoformat() if self.deadline else None
        return d


_DEFAULT_MATCHER: DepartmentMatcher | None = None


def default_matcher() -> DepartmentMatcher:
    global _DEFAULT_MATCHER
    if _DEFAULT_MATCHER is None:
        _DEFAULT_MATCHER = build_matcher()
    return _DEFAULT_MATCHER


def _title(text: str, company: str | None, role: str | None) -> str:
    if company and role:
        return f"{company} · {role}"
    if company:
        return company
    for line in text.splitlines():
        line = clean_value(strip_emoji(line).replace("*", ""), 90)
        if len(line) >= 4:
            return line
    return "Untitled message"


def _summary(text: str, limit: int = 240) -> str:
    flat = re.sub(r"\s+", " ", strip_emoji(text)).strip()
    return flat if len(flat) <= limit else flat[: limit - 1].rsplit(" ", 1)[0] + "…"


def round_label_for(text: str) -> str | None:
    for pat, label in ROUND_LABELS:
        if pat.search(text):
            return label
    return None


def parse_message(
    text: str,
    *,
    posted_at: datetime,
    links: list[dict[str, str]] | None = None,
    attachments: list[Attachment] | None = None,
    known_companies: list[str] | None = None,
    matcher: DepartmentMatcher | None = None,
) -> ParsedPost:
    links = links or []
    attachments = attachments or []
    norm = normalise(text)
    urls = [lk["url"] for lk in links]
    file_names = [a.file_name for a in attachments]
    cls = classify(
        norm, links=urls, file_kinds=[a.kind for a in attachments], file_names=file_names
    )

    company = parse_company(norm, known_companies)
    role = parse_role(norm)
    post = ParsedPost(
        kind=cls.kind,
        confidence=cls.confidence,
        company=company,
        role=role,
        title=_title(norm, company, role),
        summary=_summary(text),
        links=label_links(links),
    )
    if cls.kind in ("noise",):
        return post

    post.criteria = parse_criteria(norm, matcher or default_matcher())
    post.deadline = parse_deadline(norm, posted_at)
    post.compensation = parse_compensation(norm)
    post.location = parse_location(norm)
    if cls.kind == "result":
        post.round_label = round_label_for(norm + "\n" + "\n".join(file_names)) or "Shortlist"

    # An "opportunity" with nothing concrete in it is more likely chatter: be honest about it.
    if post.kind == "opportunity" and not (
        company
        or role
        or post.deadline
        or post.criteria.any
        or any(lk["label"].startswith("Apply") for lk in post.links)
    ):
        post.kind, post.confidence = "unsorted", min(post.confidence, 0.45)
    return post
