"""Deadlines: find a date on a deadline line and parse it (day-first, IST, future-preferring)."""

from __future__ import annotations

import re
from datetime import datetime, time
from zoneinfo import ZoneInfo

import dateparser

IST = ZoneInfo("Asia/Kolkata")

_DEADLINE_LINE = re.compile(
    r"last\s*date|deadline|apply\s+(?:by|before|on or before)|register\s+(?:by|before)|"
    r"registration\s+(?:closes|ends|deadline|last date)|on\s+or\s+before|closes?\s+(?:on|at|by)|"
    r"due\s+(?:date|by)|before\s+\d|submit\s+(?:by|before)|fill\s+(?:by|before)|"
    r"form\s+(?:closes|will close)|\b(?:open|live|available|extended)\s+(?:till|until|up\s*to|upto)\b|"
    r"\bextended\s+to\b",
    re.I,
)
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_TIME = (
    r"(?:\s*(?:,|at|by|before|-|–|@)?\s*(?:\d{1,2}(?:[:.]\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.|hrs|hours)|"
    r"\d{1,2}:\d{2}|noon|midnight|eod|end of (?:the )?day))?"
)
_DATE = re.compile(
    r"(?:(?:today|tonight|tomorrow)" + _TIME + r")|"
    r"(?:\d{1,2}(?:st|nd|rd|th)?\s*(?:of\s+)?" + _MONTH + r",?\s*(?:\d{4})?" + _TIME + r")|"
    r"(?:" + _MONTH + r"\s*\d{1,2}(?:st|nd|rd|th)?,?\s*(?:\d{4})?" + _TIME + r")|"
    r"(?:\d{1,2}[/.\-]\d{1,2}(?:[/.\-]\d{2,4})?" + _TIME + r")",
    re.I,
)
_HAS_TIME = re.compile(
    r"\d\s*(?:am|pm|a\.m|p\.m|hrs|hours)|\d:\d{2}|\d\.\d{2}\s*(?:am|pm)|noon|midnight", re.I
)
_EOD = re.compile(r"eod|end of (?:the )?day|tonight|midnight", re.I)


def _parse_one(fragment: str, base: datetime) -> datetime | None:
    frag = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", fragment, flags=re.I)
    frag = re.sub(r"\beod\b|end of (?:the )?day", "", frag, flags=re.I)
    frag = re.sub(r"\b(at|by|before|@)\b", " ", frag, flags=re.I)
    frag = re.sub(r"(\d)\.(\d{2})\s*(am|pm)", r"\1:\2 \3", frag, flags=re.I)
    frag = re.sub(r"\bhrs\b|\bhours\b", "", frag, flags=re.I).strip(" ,-–")
    dt = dateparser.parse(
        frag,
        languages=["en"],
        settings={
            "DATE_ORDER": "DMY",
            "PREFER_DATES_FROM": "future",
            "RELATIVE_BASE": base.astimezone(IST).replace(tzinfo=None),
            "TIMEZONE": "Asia/Kolkata",
            "RETURN_AS_TIMEZONE_AWARE": True,
            "PREFER_DAY_OF_MONTH": "first",
        },
    )
    if dt is None:
        return None
    dt = dt.astimezone(IST)
    if not _HAS_TIME.search(fragment) or _EOD.search(fragment):
        dt = datetime.combine(dt.date(), time(23, 59), tzinfo=IST)
    return dt


def parse_deadline(text: str, posted_at: datetime) -> datetime | None:
    """Earliest sensible deadline on a deadline line; None when no line looks like one."""
    found: list[datetime] = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not _DEADLINE_LINE.search(line):
            continue
        # the date is often on the same line, sometimes on the next one ("Last date:\n 5th Dec")
        for candidate in (line, lines[i + 1] if i + 1 < len(lines) else ""):
            for m in _DATE.finditer(candidate):
                dt = _parse_one(m.group(0), posted_at)
                if (
                    dt is not None
                    and dt >= posted_at.astimezone(IST).replace(hour=0, minute=0)
                    and ((dt - posted_at).days <= 366)
                ):
                    found.append(dt)
            if found:
                break
        if found:
            break
    return min(found) if found else None
