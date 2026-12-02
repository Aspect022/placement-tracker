"""Company, role, compensation and location."""

from __future__ import annotations

import re

from rapidfuzz import fuzz, process

from placement_tracker.parser.text import clean_value, strip_emoji

COMPANY_ALIASES = {
    "tata consultancy services": "TCS",
    "tcs": "TCS",
    "infosys limited": "Infosys",
    "wipro limited": "Wipro",
    "hcl technologies": "HCLTech",
    "hcl tech": "HCLTech",
    "hcl": "HCLTech",
    "accenture solutions": "Accenture",
    "cognizant technology solutions": "Cognizant",
    "cts": "Cognizant",
    "larsen & toubro": "L&T",
    "larsen and toubro": "L&T",
}

_LABELLED_COMPANY = [
    re.compile(
        r"^\s*(?:name of the\s+)?(?:company|organi[sz]ation|employer|recruiter|firm)"
        r"(?:\s*name)?\s*[:\-–]\s*(.+)$",
        re.I | re.M,
    ),
    re.compile(r"\bhiring\s+(?:by|at|from)\s+([A-Z][\w&.]*(?:\s+[A-Z][\w&.]*){0,4})", re.M),
    re.compile(
        r"(?:^|(?<=[.!?]\s))\s*([A-Z][\w&.]*(?:\s+(?!(?:Is|Are|Now)\b)[A-Z][\w&.]*){0,4})\s+"
        r"(?:is\s+|are\s+)?(?:now\s+)?(?:[Hh]iring|HIRING|[Rr]ecruiting)\b",
        re.M,
    ),
    re.compile(
        r"\b(?:[Ii]nternships?|[Oo]pportunit(?:y|ies)|[Oo]penings?|[Vv]acanc(?:y|ies)|[Jj]obs?)\s+"
        r"(?:at|with)\s+([A-Z][\w&.]*(?:\s+[A-Z][\w&.]*){0,4})"
    ),
    re.compile(
        r"\b(?:campus|placement|recruitment|hiring|pool)\s+drive\s+(?:of|by|for|from)\s+"
        r"([A-Z][\w&.]*(?:\s+[A-Z][\w&.]*){0,4})",
        re.M | re.I,
    ),
    re.compile(
        r"^\s*([A-Z][\w&.]*(?:\s+(?!(?:On|Off|ON|OFF|Campus|CAMPUS)\b)[A-Z][\w&.]*){0,4})\s*[-–:|]?\s*"
        r"(?:[Oo]n|[Oo]ff|ON|OFF)?[- ]?(?:[Cc]ampus|CAMPUS)\s+(?:[Dd]rive|DRIVE|[Rr]ecruitment|[Hh]iring)",
        re.M,
    ),
    re.compile(r"#([A-Z][A-Za-z0-9]{2,30})\b"),
]
_GENERIC_ROLE = re.compile(r"^(multiple|various|several|many|different|the following)\b", re.I)
_ROLE = re.compile(
    r"^\s*(?:job\s+)?(?:role|designation|position|profile|job\s+title|post)s?\s*(?:offered)?"
    r"\s*[:\-–]\s*(.+)$",
    re.I | re.M,
)
_ROLE_INLINE = re.compile(
    r"\b(?:for\s+the\s+(?:role|position|post)\s+of|hiring\s+for(?:\s+the\s+role\s+of)?)\s+"
    r"([A-Za-z][\w/&+\- ]{2,50}?)(?:\s+(?:role|position|at|in|with)\b|[,.!\n(]|$)",
    re.I,
)
_COMP = re.compile(
    r"^\s*(?:ctc|package|stipend|salary|compensation|pay|remuneration)(?:\s*\([^)]*\))?"
    r"(?:\s+[a-z]+){0,3}\s*[:\-–]\s*(.+)$",
    re.I | re.M,
)
_COMP_AMOUNT = re.compile(
    r"(?:₹|rs\.?|inr)?\s*\d[\d,]*(?:\.\d+)?\s*(?:-\s*\d[\d,]*(?:\.\d+)?\s*)?"
    r"(?:lpa|lakhs?(?:\s*per\s*annum)?|l\.p\.a|k\s*/\s*month|k per month|/\s*month|"
    r"per month)",  # never bare "pm": "5:00 PM" is a time, not pay
    re.I,
)
_LOCATION = re.compile(
    r"^\s*(?:job\s+|work\s+)?(?:location|place\s+of\s+posting|posting|work\s+place)s?"
    r"\s*[:\-–]\s*(.+)$",
    re.I | re.M,
)

_GENERIC_FIRST = re.compile(
    r"^(dear|hello|hi|greetings|attention|important|note|notice|update|reminder|urgent|good|all|"
    r"students|final|placement|training|congratulations|kind|please|the|this|hey|job|internship|"
    r"opportunity|registration|announcement|shortlist|result|venue|exciting)\b",
    re.I,
)
_STOP_COMPANY = {
    "we",
    "our",
    "the",
    "this",
    "all",
    "students",
    "placement",
    "cell",
    "tpo",
    "college",
}


def _first_line_company(text: str) -> str | None:
    for raw in text.splitlines()[:2]:
        line = clean_value(strip_emoji(raw).replace("*", ""), 60)
        if not line or _GENERIC_FIRST.match(line):
            continue
        words = line.split()
        if 1 <= len(words) <= 4 and all(w[:1].isupper() or w[:1].isdigit() for w in words):
            return line
        return None
    return None


def normalise_company(name: str, known: list[str] | None = None) -> str:
    name = clean_value(
        re.sub(r"\b(pvt\.?|private|ltd\.?|limited|inc\.?|llp|corp\.?)\b", "", name, flags=re.I), 60
    )
    alias = COMPANY_ALIASES.get(name.lower())
    if alias:
        return alias
    if known:
        hit = process.extractOne(name, known, scorer=fuzz.WRatio, score_cutoff=90)
        if hit:
            return hit[0]
    return name


def find_known_company(text: str, known: list[str] | None) -> str | None:
    """A company we've seen before, mentioned anywhere (results/updates rarely label it)."""
    for name in sorted(known or [], key=len, reverse=True):
        if len(name) >= 3 and re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.I):
            return name
    return None


def parse_company(text: str, known: list[str] | None = None) -> str | None:
    for pat in _LABELLED_COMPANY:
        m = pat.search(text)
        if m:
            value = clean_value(strip_emoji(m.group(1).splitlines()[0]), 60)
            value = re.split(r"\s+(?:is|are|for|has|invites|presents)\b", value)[0]
            if value and value.lower() not in _STOP_COMPANY and len(value) >= 2:
                return normalise_company(value, known)
    hit = find_known_company(text, known)
    if hit:
        return hit
    first = _first_line_company(text)
    return normalise_company(first, known) if first else None


def parse_role(text: str) -> str | None:
    m = _ROLE.search(text) or _ROLE_INLINE.search(text)
    if not m:
        return None
    role = clean_value(strip_emoji(m.group(1)), 80)
    return None if _GENERIC_ROLE.match(role) else role


def parse_compensation(text: str) -> str | None:
    m = _COMP.search(text)
    if m and re.search(r"\d", m.group(1)):
        return clean_value(m.group(1), 60)
    m = _COMP_AMOUNT.search(text)
    return clean_value(m.group(0), 60) if m else None


def parse_location(text: str) -> str | None:
    m = _LOCATION.search(text)
    return clean_value(strip_emoji(m.group(1)), 80) if m else None
