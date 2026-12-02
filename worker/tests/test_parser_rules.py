"""Focused tests for individual parser rules (edge cases from PLAN.md §23)."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from placement_tracker.parser.criteria import (
    parse_backlogs,
    parse_batches,
    parse_cgpa,
    parse_departments,
    parse_percentages,
)
from placement_tracker.parser.dates import parse_deadline
from placement_tracker.parser.departments import build_matcher
from placement_tracker.parser.fields import parse_compensation
from placement_tracker.parser.links import label_for

IST = ZoneInfo("Asia/Kolkata")
M = build_matcher()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("CGPA 7.5 (no rounding off)", 7.5),
        ("7.5 CGPA and above", 7.5),
        ("above 7.5 CGPA", 7.5),
        ("Minimum CGPA of 6.75", 6.75),
        ("CGPA: 8", 8.0),
        ("CGPA >= 7", 7.0),
        ("Should have 60% marks", None),
        ("CGPA 75", None),  # out of range: not a CGPA
    ],
)
def test_cgpa(text, expected):
    assert parse_cgpa(text) == expected


def test_percentages_throughout():
    p = parse_percentages("60% throughout")
    assert (p.tenth, p.twelfth, p.ug) == (60, 60, 60)


def test_percentages_separate_values():
    p = parse_percentages("10th: 70%, 12th/Diploma: 65%, B.E: 60%")
    assert (p.tenth, p.twelfth, p.ug) == (70, 65, 60)


def test_percentages_shared_value():
    p = parse_percentages("SSLC & PUC - 60% each")
    assert (p.tenth, p.twelfth, p.ug) == (60, 60, None)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("No active backlogs", (0, None)),
        ("No standing arrears", (0, None)),
        ("Backlogs: Nil", (0, None)),
        ("No history of backlogs", (0, False)),
        ("Maximum 1 backlog", (1, None)),
        ("Up to 2 active backlogs allowed", (2, None)),
        ("Backlogs allowed", (None, None)),
        ("Nothing about it", (None, None)),
    ],
)
def test_backlogs(text, expected):
    assert parse_backlogs(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2025 & 2026 batch", [2025, 2026]),
        ("YOP 2026", [2026]),
        ("Year of passing: 2025/2026", [2025, 2026]),
        ("'26 passouts", [2026]),
        ("2025-26 passouts", [2026]),
        ("2026 graduates only", [2026]),
        ("Founded in 2019, hiring now", None),
    ],
)
def test_batches(text, expected):
    assert parse_batches(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Eligible branches: CSE, ISE, ECE", ["CSE", "ECE", "ISE"]),
        ("Branch: Computer Science & Engineering, Electronics & Communication", ["CSE", "ECE"]),
        ("Eligible: All branches", None),
        ("Open to all streams", None),
        (
            "Eligible: circuit branches",
            ["AIDS", "AIML", "CSE", "ECE", "EEE", "EIE", "ETE", "ISE", "IT"],
        ),
        ("Eligibility: CS & allied branches", ["AIDS", "AIML", "CSE", "ISE", "IT"]),
        # company names outside an eligibility context don't count
        ("ECE Solutions is hiring", None),
        # 'is' / 'it' / 'me' in normal prose are not departments
        ("Eligibility: it is open for me and CSE", ["CSE"]),
    ],
)
def test_departments(text, expected):
    got = parse_departments(text, M)
    assert (sorted(got) if got else got) == expected


def test_departments_from_eligibility_block():
    text = "Eligibility:\n- CSE, ECE\n- 2026 batch\n\nAbout ECE Corp: great place"
    assert sorted(parse_departments(text, M)) == ["CSE", "ECE"]


POSTED = datetime(2026, 12, 1, 10, 0, tzinfo=IST)


@pytest.mark.parametrize(
    ("text", "posted", "expected"),
    [
        ("Last date: 05/12", POSTED, datetime(2026, 12, 5, 23, 59, tzinfo=IST)),  # day-first
        ("Apply by 5th Dec, 11:59 PM", POSTED, datetime(2026, 12, 5, 23, 59, tzinfo=IST)),
        ("Deadline: today EOD", POSTED, datetime(2026, 12, 1, 23, 59, tzinfo=IST)),
        ("Register by tomorrow 10 AM", POSTED, datetime(2026, 12, 2, 10, 0, tzinfo=IST)),
        ("Last date:\n8th December", POSTED, datetime(2026, 12, 8, 23, 59, tzinfo=IST)),
        # posted late December, deadline in early January with no year -> next year
        (
            "Last date: 3rd Jan",
            datetime(2026, 12, 28, 9, 0, tzinfo=IST),
            datetime(2027, 1, 3, 23, 59, tzinfo=IST),
        ),
        ("Interview on 12th Dec", POSTED, None),  # not a deadline line
    ],
)
def test_deadline(text, posted, expected):
    assert parse_deadline(text, posted) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("CTC: 6.5 LPA", "6.5 LPA"),
        ("Stipend: 30k/month", "30k/month"),
        ("Offer of 12 LPA for the role", "12 LPA"),
        ("₹25,000 per month during training", "₹25,000 per month"),
        # bug found in the demo: a time like "5:00 PM" is not pay
        ("Deadline: Dec 9, 2026 5:00 PM", None),
        ("Reporting at 9 PM sharp", None),
    ],
)
def test_compensation(text, expected):
    assert parse_compensation(text) == expected


@pytest.mark.parametrize(
    ("url", "label"),
    [
        ("https://forms.gle/abc", "Apply (Google Form)"),
        ("https://docs.google.com/forms/d/e/x/viewform", "Apply (Google Form)"),
        ("https://drive.google.com/file/d/1/view", "Document"),
        ("https://unstop.com/jobs/x", "Apply"),
        ("https://acme.example.com/careers/123", "Apply"),
        ("https://t.me/c/1/2", "Telegram"),
        ("https://example.org/page", "example.org"),
    ],
)
def test_link_labels(url, label):
    assert label_for(url) == label
