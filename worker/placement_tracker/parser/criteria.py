"""Eligibility criteria: CGPA, percentages, backlogs, batches, departments, other conditions.

Every field stays None ("not mentioned") unless a rule is confident. Anything that looks like a
criterion but can't be evaluated automatically is appended to `other_criteria` for display.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from placement_tracker.parser.departments import DepartmentMatcher

NUM = r"(\d{1,2}(?:\.\d{1,2})?)"


@dataclass
class Criteria:
    min_cgpa: float | None = None
    min_tenth_pct: float | None = None
    min_twelfth_pct: float | None = None
    min_ug_pct: float | None = None
    max_active_backlogs: int | None = None
    allow_history_of_backlogs: bool | None = None
    departments: list[str] | None = None
    batches: list[int] | None = None
    diploma_allowed: bool | None = None
    gender: str | None = None
    other_criteria: list[str] = field(default_factory=list)

    @property
    def any(self) -> bool:
        return any(
            v not in (None, [])
            for v in (
                self.min_cgpa,
                self.min_tenth_pct,
                self.min_twelfth_pct,
                self.min_ug_pct,
                self.max_active_backlogs,
                self.allow_history_of_backlogs,
                self.departments,
                self.batches,
                self.diploma_allowed,
                self.gender,
                self.other_criteria,
            )
        )


# --- CGPA -------------------------------------------------------------------
_CGPA_WORD = r"(?:cgpa|cpi|gpa|sgpa|c\.g\.p\.a)"
_CGPA_PATTERNS = [
    re.compile(
        _CGPA_WORD + r"\s*(?:of|>=|>|:|-|=|is|should be|must be|criteria|cut-?off)?\s*"
        r"(?:minimum|min\.?|above|atleast|at least|or above|and above|greater than)?\s*"
        r"(?:of\s*)?" + NUM + r"(?!\s*%)",
        re.I,
    ),
    re.compile(
        r"(?:minimum|min\.?|above|atleast|at least)\s*(?:of\s*)?" + NUM + r"\s*" + _CGPA_WORD, re.I
    ),
    re.compile(NUM + r"\s*(?:\+\s*)?" + _CGPA_WORD, re.I),
]


def parse_cgpa(text: str) -> float | None:
    for pat in _CGPA_PATTERNS:
        for m in pat.finditer(text):
            v = float(m.group(1))
            if 0 < v <= 10:
                return v
    return None


# --- percentages --------------------------------------------------------------
_PCT = re.compile(r"(\d{2,3}(?:\.\d{1,2})?)\s*%")
_TENTH = re.compile(
    r"\b(10th|10\s?th|xth|sslc|ssc|class\s?10|secondary)\b|\bx\b(?=\s*(?:&|and|,|/|th|std))", re.I
)
_TWELFTH = re.compile(
    r"\b(12th|12\s?th|xiith|xii|puc|pu|hsc|class\s?12|intermediate|higher secondary|"
    r"diploma)\b",
    re.I,
)
_UG = re.compile(
    r"\b(ug|graduation|degree|b\.?\s?e|b\.?\s?tech|engineering|aggregate|be/b\.?tech)\b", re.I
)
_ALL = re.compile(
    r"throughout|all academics|in all|across all|10th,? 12th,? (?:and|&) (?:ug|degree|be)", re.I
)


@dataclass
class Percentages:
    tenth: float | None = None
    twelfth: float | None = None
    ug: float | None = None


def parse_percentages(text: str) -> Percentages:
    out = Percentages()
    for line in text.splitlines():
        pcts = [float(p) for p in _PCT.findall(line) if 30 <= float(p) <= 100]
        if not pcts:
            continue
        low = line.lower()
        if "cgpa" in low and len(pcts) == 1 and not (_TENTH.search(line) or _TWELFTH.search(line)):
            # "60% or 6.0 CGPA" -> CGPA wins; the % is its equivalent
            continue
        v = pcts[0]
        if _ALL.search(line):
            out.tenth = out.tenth or v
            out.twelfth = out.twelfth or v
            out.ug = out.ug or v
            continue
        # one value per marker, in order of appearance when several are listed
        markers = []
        for name, pat in (("tenth", _TENTH), ("twelfth", _TWELFTH), ("ug", _UG)):
            m = pat.search(line)
            if m:
                markers.append((m.start(), name))
        markers.sort()
        if not markers:
            continue
        if len(pcts) >= len(markers):
            pairs = zip((n for _, n in markers), pcts, strict=False)
        else:  # "10th & 12th: 60%" -> same value for each
            pairs = ((n, v) for _, n in markers)
        for name, val in pairs:
            if getattr(out, name) is None:
                setattr(out, name, val)
    return out


# --- backlogs -------------------------------------------------------------------
_BL = r"(?:backlogs?|arrears?|kts?|atkts?)"
_NO_HISTORY = re.compile(
    r"no\s+(?:history\s+of\s+"
    + _BL
    + r"|"
    + _BL
    + r"\s+history|previous\s+"
    + _BL
    + r")|"
    + _BL
    + r"\s+history\s*[:\-]?\s*(?:not allowed|no|nil)",
    re.I,
)
_NO_ACTIVE = re.compile(
    r"no\s+(?:active|current|standing|live|pending)?\s*" + _BL + r"|"
    r"zero\s+" + _BL + r"|" + _BL + r"\s*[:\-]\s*(?:nil|none|0|no|not allowed)\b|"
    r"without\s+(?:any\s+)?(?:active\s+)?" + _BL + r"|"
    r"" + _BL + r"\s+(?:are\s+)?not\s+allowed|"
    r"should\s+not\s+have\s+(?:any\s+)?(?:active\s+)?" + _BL,
    re.I,
)
_MAX = re.compile(
    r"(?:max(?:imum)?\.?\s*(?:of\s*)?|up\s*to\s*|upto\s*|<=\s*)(\d)\s*(?:active\s+)?"
    + _BL
    + r"|(\d)\s*(?:active\s+)?"
    + _BL
    + r"\s*(?:are\s+)?(?:allowed|permitted)",
    re.I,
)


def parse_backlogs(text: str) -> tuple[int | None, bool | None]:
    if _NO_HISTORY.search(text):
        return 0, False
    m = _MAX.search(text)
    if m:
        return int(m.group(1) or m.group(2)), None
    if _NO_ACTIVE.search(text):
        return 0, None
    return None, None


# --- batches --------------------------------------------------------------------
_YEAR = r"(20[1-3]\d)"
_BATCH_PATTERNS = [
    re.compile(
        _YEAR + r"(?:\s*(?:&|and|/|,|or)\s*" + _YEAR + r")*\s*(?:batch(?:es)?|pass\s*-?\s*outs?|"
        r"passing out|graduates?|grads?)\b",
        re.I,
    ),
    re.compile(
        r"(?:batch(?:es)?|passing\s*out|pass\s*-?\s*out|yop|year\s+of\s+passing|graduating(?: year)?|"
        r"year\s+of\s+graduation)\s*(?:year)?\s*(?:of\s*)?[:\-]?\s*"
        + _YEAR
        + r"(?:\s*(?:&|and|/|,|or)\s*"
        + _YEAR
        + r")*",
        re.I,
    ),
]
_SHORT_YEAR = re.compile(r"(?:'|’)(\d{2})\s*(?:batch|pass\s*-?\s*outs?|grads?|graduates?)", re.I)
_RANGE_YEAR = re.compile(r"(20[1-3]\d)\s*-\s*(\d{2})\s*(?:batch|pass\s*-?\s*outs?)", re.I)


def parse_batches(text: str) -> list[int] | None:
    years: set[int] = set()
    for m in _RANGE_YEAR.finditer(text):  # "2025-26 passouts" -> 2026
        years.add(2000 + int(m.group(2)))
    text_wo_ranges = _RANGE_YEAR.sub(" ", text)
    for pat in _BATCH_PATTERNS:
        for m in pat.finditer(text_wo_ranges):
            years.update(int(y) for y in re.findall(_YEAR, m.group(0)))
    for line in text.splitlines():  # "'26 and '27 passouts"
        if _SHORT_YEAR.search(line):
            years.update(2000 + int(y) for y in re.findall(r"(?:'|’)(\d{2})\b", line))
    return sorted(years) or None


# --- departments ------------------------------------------------------------------
_CONTEXT = re.compile(
    r"eligib|branch|department|dept|stream|discipline|speciali[sz]ation|"
    r"\bcourses?\b|\bdegree\b|b\.?\s?e\b|b\.?\s?tech",
    re.I,
)
_HEADING = re.compile(r"^\s*eligibility(\s+criteria)?\s*[:\-]?\s*$", re.I)
_EXCEPT = re.compile(r"\b(except|excluding|other than|apart from|but not)\b", re.I)


def _eligibility_lines(text: str) -> list[str]:
    out, in_block = [], False
    for line in text.splitlines():
        if not line.strip():
            in_block = False
            continue
        if _HEADING.match(line):
            in_block = True
            continue
        if in_block or _CONTEXT.search(line):
            out.append(line)
    return out


def parse_departments(text: str, matcher: DepartmentMatcher) -> list[str] | None:
    found: list[str] = []
    for line in _eligibility_lines(text):
        exc = _EXCEPT.search(line)
        head, tail = (line[: exc.start()], line[exc.end() :]) if exc else (line, "")
        group_hit = False
        for pat, codes in matcher.groups:
            if pat.search(head):
                group_hit = True
                if codes is None:
                    if exc:
                        excluded = set(matcher.find(tail))
                        return [c for c in matcher.codes if c not in excluded] if excluded else None
                    return None
                found.extend(codes)
        if not group_hit:
            found.extend(matcher.find(head))
    unique = list(dict.fromkeys(found))
    return unique or None


# --- other conditions -------------------------------------------------------------
_FEMALE = re.compile(
    r"(only\s+(?:female|women|girls)|(?:female|women|girl)\s+(?:candidates|students)\s+only|"
    r"women\s+only)",
    re.I,
)
_MALE = re.compile(
    r"(only\s+(?:male|men|boys)|(?:male|boy)\s+(?:candidates|students)\s+only)", re.I
)
_DIPLOMA_NO = re.compile(
    r"diploma\s+(?:students|candidates|holders)?\s*(?:are\s+)?not\s+(?:eligible|allowed)|"
    r"no\s+diploma|lateral\s+entry\s+(?:students\s+)?(?:are\s+)?not\s+(?:eligible|allowed)",
    re.I,
)
_DIPLOMA_YES = re.compile(
    r"diploma\s+(?:students|candidates|holders)?\s*(?:are\s+)?(?:also\s+)?"
    r"(?:eligible|allowed)",
    re.I,
)
_OTHER = re.compile(
    r"\b(bond|service agreement|year gap|gap in (?:education|studies)|no gaps?|"
    r"education gap|relocat|night shifts?|rotational shifts?)\b",
    re.I,
)


def parse_criteria(text: str, matcher: DepartmentMatcher) -> Criteria:
    c = Criteria()
    c.min_cgpa = parse_cgpa(text)
    pct = parse_percentages(text)
    c.min_tenth_pct, c.min_twelfth_pct, c.min_ug_pct = pct.tenth, pct.twelfth, pct.ug
    if c.min_cgpa is not None:
        c.min_ug_pct = None  # "60% or 6.0 CGPA": the CGPA is the one we can check exactly
    c.max_active_backlogs, c.allow_history_of_backlogs = parse_backlogs(text)
    c.batches = parse_batches(text)
    c.departments = parse_departments(text, matcher)
    if _FEMALE.search(text):
        c.gender = "female"
    elif _MALE.search(text):
        c.gender = "male"
    if _DIPLOMA_NO.search(text):
        c.diploma_allowed = False
    elif _DIPLOMA_YES.search(text):
        c.diploma_allowed = True
    for line in text.splitlines():
        if _OTHER.search(line):
            c.other_criteria.append(re.sub(r"\s+", " ", line).strip()[:200])
    return c
