"""Decide what kind of post a message is, with a confidence score. Ties go to 'unsorted'."""

from __future__ import annotations

import re
from dataclasses import dataclass

from placement_tracker.parser.text import strip_emoji

_SIGNALS: dict[str, list[tuple[str, float]]] = {
    "opportunity": [
        (r"\bhiring\b", 2),
        (r"\b(campus|pool|placement|recruitment|off-?campus|on-?campus)\s+drive\b", 2),
        (r"\bdrive\b", 1),
        (r"\bregistration\b", 1),
        (r"\bregister\b", 1.5),
        (r"\bapply\b", 1.5),
        (r"\beligib(le|ility)\b", 1.5),
        (r"\bctc\b", 2),
        (r"\bstipend\b", 2),
        (r"\bpackage\b", 1),
        (r"\blpa\b", 2),
        (r"\bjob description\b|\bjd\b", 1.5),
        (r"\binternship\b", 1.5),
        (r"\b(role|designation|position)\s*[:\-]", 1.5),
        (r"\blast date\b|\bdeadline\b", 1.5),
        (r"\bopenings?\b|\bvacanc(y|ies)\b", 1.5),
        (r"\bjob location\b", 1),
    ],
    "result": [
        (r"\bshort-?listed\b", 3),
        (r"\bshortlist\b", 2.5),
        (r"\bselected\b", 2),
        (r"\bresults?\b", 2),
        (r"\blist of (the )?(students|candidates)\b", 2.5),
        (r"\bqualified\b", 2),
        (r"\bcleared\b", 2),
        (r"\bcongratulations?\b|\bcongrats\b", 2),
        (r"\boffer letters?\b", 1.5),
        (r"\bplaced\b", 1.5),
    ],
    "update": [
        (r"\breschedul", 3),
        (r"\bpostpone", 3),
        (
            r"\b(deadline|last date|date|registrations?)\s+(has been\s+|is\s+|are\s+)?extended\b|"
            r"\bextended\s+(till|until|up\s*to|to)\b",
            3,
        ),
        (r"\bpreponed\b", 3),
        (r"\bextended\b", 3),
        (r"\bvenue\b", 1.5),
        (r"\breminder\b", 2.5),
        (r"\btimings?\b", 1),
        (r"\bround\s*(2|3|ii|iii|two|three)\b", 1.5),
        (r"\binterview schedule\b", 2),
        (r"\bwill be conducted\b", 1),
        (r"\breport(ing)? (at|to|time)\b", 1.5),
        (r"\bpre-?placement talk\b|\bppt\b", 1.5),
        (r"\btest link\b|\bassessment link\b", 2),
        (r"\bcancell?ed\b", 2.5),
        (r"\bupdate\b", 1),
    ],
    "announcement": [
        (r"\btraining\b", 2),
        (r"\bworkshop\b", 2),
        (r"\bsession\b", 1.5),
        (r"\borientation\b", 2),
        (r"\bmandatory\b", 1),
        (r"\bseminar\b", 2),
        (r"\bwebinar\b", 2),
        (r"\battendance\b", 1.5),
        (r"\bmock (test|interview)s?\b", 2),
        (r"\bresume\b", 1),
        (r"\bholiday\b", 2),
    ],
}
_COMPILED = {k: [(re.compile(p, re.I), w) for p, w in v] for k, v in _SIGNALS.items()}

_NOISE_WORDS = re.compile(
    r"^(ok(ay)?|k|thanks?( you)?|thank u|noted|done|yes|no|sure|received|"
    r"good (morning|evening|night)|hi|hello|welcome|congrats|👍)[\s.!]*$",
    re.I,
)


@dataclass(frozen=True)
class Classification:
    kind: str  # opportunity | result | update | announcement | unsorted | noise
    confidence: float
    scores: dict[str, float]


def classify(
    text: str,
    *,
    links: list[str],
    file_kinds: list[str],
    file_names: list[str],
    threshold: float = 0.5,
) -> Classification:
    bare = strip_emoji(text).strip()
    has_files = bool(file_kinds)
    if not has_files and not links and (len(bare) < 15 or _NOISE_WORDS.match(bare)):
        return Classification("noise", 1.0, {})

    haystack = text + "\n" + "\n".join(file_names)
    scores = {k: sum(w for pat, w in pats if pat.search(haystack)) for k, pats in _COMPILED.items()}

    form_link = any("forms.gle" in u or "docs.google.com/forms" in u for u in links)
    if form_link:
        scores["opportunity"] += 2
    sheet_or_pdf = any(k in ("sheet", "pdf") for k in file_kinds)
    if sheet_or_pdf and scores["result"] > 0:
        scores["result"] += 2.5
    if scores["update"] > 0 and form_link and scores["opportunity"] >= 3:
        scores["update"] -= 1.5  # a new registration link means it's a (re)opened drive

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (top, top_score), (_, second) = ranked[0], ranked[1]
    if top_score < 2:
        return Classification("unsorted", 0.0, scores)
    if top_score == second:
        return Classification("unsorted", 0.4, scores)
    confidence = round(min(1.0, (top_score - second) / top_score + 0.35), 2)
    if confidence < threshold:
        return Classification("unsorted", confidence, scores)
    return Classification(top, confidence, scores)
