"""Department list and aliases.

The live list lives in the `departments` table (editable per college, seeded by migration 0002
with the same defaults). Aliases written in ALL CAPS and up to 4 letters (e.g. "IS", "ME", "IT")
match case-sensitively, so ordinary words like "is"/"me"/"it" never count as departments.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

DEFAULT_DEPARTMENTS: dict[str, tuple[str, list[str]]] = {
    "CSE": (
        "Computer Science and Engineering",
        [
            "CSE",
            "CS",
            "CS&E",
            "Computer Science",
            "Computer Science and Engineering",
            "Computer Science & Engineering",
            "Computer Science Engineering",
            "Computer Engineering",
        ],
    ),
    "ISE": (
        "Information Science and Engineering",
        [
            "ISE",
            "IS",
            "IS&E",
            "Information Science",
            "Information Science and Engineering",
            "Information Science & Engineering",
        ],
    ),
    "IT": ("Information Technology", ["IT", "Information Technology"]),
    "ECE": (
        "Electronics and Communication Engineering",
        [
            "ECE",
            "EC",
            "E&C",
            "E & C",
            "Electronics and Communication",
            "Electronics & Communication",
            "Electronics and Communications",
        ],
    ),
    "EEE": (
        "Electrical and Electronics Engineering",
        [
            "EEE",
            "EE",
            "E&E",
            "E & E",
            "Electrical and Electronics",
            "Electrical & Electronics",
            "Electrical Engineering",
        ],
    ),
    "EIE": (
        "Electronics and Instrumentation Engineering",
        ["EIE", "EI", "E&I", "Electronics and Instrumentation", "Instrumentation"],
    ),
    "ETE": (
        "Electronics and Telecommunication Engineering",
        ["ETE", "TCE", "Telecommunication", "Electronics and Telecommunication"],
    ),
    "AIML": (
        "Artificial Intelligence and Machine Learning",
        [
            "AIML",
            "AI&ML",
            "AI & ML",
            "AI-ML",
            "AI/ML",
            "Artificial Intelligence and Machine Learning",
            "Artificial Intelligence & Machine Learning",
        ],
    ),
    "AIDS": (
        "Artificial Intelligence and Data Science",
        [
            "AIDS",
            "AI&DS",
            "AI & DS",
            "AI-DS",
            "AI/DS",
            "Artificial Intelligence and Data Science",
            "Artificial Intelligence & Data Science",
            "Data Science",
        ],
    ),
    "ME": ("Mechanical Engineering", ["ME", "Mech", "Mechanical", "Mechanical Engineering"]),
    "CV": ("Civil Engineering", ["CV", "Civil", "Civil Engineering"]),
    "CH": ("Chemical Engineering", ["Chemical", "Chemical Engineering"]),
    "BT": ("Biotechnology", ["BT", "Biotech", "Biotechnology", "Bio Technology"]),
    "IEM": (
        "Industrial Engineering and Management",
        ["IEM", "IM", "Industrial Engineering", "Industrial Engineering and Management"],
    ),
    "AE": ("Aerospace Engineering", ["Aerospace", "Aeronautical", "Aerospace Engineering"]),
}

# Group phrases -> department codes. None = open to all branches.
DEFAULT_DEPARTMENT_GROUPS: dict[str, list[str] | None] = {
    r"circuit (branches|departments|streams)": [
        "CSE",
        "ISE",
        "IT",
        "ECE",
        "EEE",
        "EIE",
        "ETE",
        "AIML",
        "AIDS",
    ],
    r"(cs|cse|computer science)\s*(&|and|/)?\s*(allied|related)( branches)?": [
        "CSE",
        "ISE",
        "IT",
        "AIML",
        "AIDS",
    ],
    r"(cs|cse)\s*/\s*it\s*(&|and)?\s*(allied|related)?( branches)?": [
        "CSE",
        "ISE",
        "IT",
        "AIML",
        "AIDS",
    ],
    r"(all|any)\s+(the\s+)?(branches|branch|departments|department|disciplines|discipline|streams|"
    r"stream|engineering branches)": None,
    r"open (to|for) all": None,
}


@dataclass(frozen=True)
class DepartmentMatcher:
    patterns: dict[str, re.Pattern[str]]
    groups: list[tuple[re.Pattern[str], list[str] | None]]

    @property
    def codes(self) -> list[str]:
        return list(self.patterns)

    def find(self, text: str) -> list[str]:
        return [code for code, pat in self.patterns.items() if pat.search(text)]


def _alias_regex(aliases: list[str]) -> re.Pattern[str]:
    sensitive, insensitive = [], []
    for a in sorted(set(aliases), key=len, reverse=True):
        esc = re.escape(a).replace(r"\ ", r"\s*")
        (sensitive if a.isupper() and len(a.replace("&", "")) <= 4 else insensitive).append(esc)
    parts = []
    if insensitive:
        parts.append("(?i:" + "|".join(insensitive) + ")")
    if sensitive:
        parts.append("|".join(sensitive))
    return re.compile(r"(?<![A-Za-z0-9&])(?:" + "|".join(parts) + r")(?![A-Za-z0-9&])")


def build_matcher(
    departments: dict[str, tuple[str, list[str]]] | None = None,
    groups: dict[str, list[str] | None] | None = None,
) -> DepartmentMatcher:
    departments = departments or DEFAULT_DEPARTMENTS
    groups = DEFAULT_DEPARTMENT_GROUPS if groups is None else groups
    return DepartmentMatcher(
        patterns={
            code: _alias_regex([code, *aliases]) for code, (_, aliases) in departments.items()
        },
        groups=[(re.compile(p, re.I), codes) for p, codes in groups.items()],
    )
