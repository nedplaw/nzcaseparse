"""Tells a court-issued judgment from a law report, which the parser does not read."""
from __future__ import annotations

import re

from .layout import Line
from .metadata.patterns import COURT_LINE

# A law report's court line: "Supreme Court of New Zealand", "Court of Appeal", "Privy Council (New Zealand)"
LAW_REPORT_COURT_LINE = re.compile(
    r"^(Supreme Court of New Zealand|Court of Appeal|High Court|"
    r"Privy Council(?:\s*\([A-Za-z ]+\))?)(?=\s*$|\s+(?!of\b))",
    re.I,
)
REGISTRY_THEN_CITATION = re.compile(r";\s*\[\d{4}\]\s+NZ")  # "Wellington; [1990] NZCA 12" on a report's file line
CATCHWORD_DASH = re.compile(r"[–—]|\s-\s")  # en or em dash, or a spaced hyphen
COURT_LINE_WINDOW = 12  # front-matter lines searched for a court-issued court line
REPORT_HEAD_WINDOW = 6  # lines in which a report's court name or registry line sits
CATCHWORD_WINDOW = 5  # lines after a report's court name searched for a catchword dash


def is_court_issued(front_matter: list[Line]) -> bool:
    """False for a law report, found by its registry-and-citation line or by a court name followed by a
    catchword line. Anything else is taken as court-issued, and what is missing shows in the fields."""
    if COURT_LINE.search("\n".join(line.text for line in front_matter[:COURT_LINE_WINDOW])):
        return True
    head = front_matter[:REPORT_HEAD_WINDOW]
    if any(REGISTRY_THEN_CITATION.search(line.text) for line in head):
        return False
    court = next((i for i, line in enumerate(head) if LAW_REPORT_COURT_LINE.match(line.text)), None)
    if court is not None:
        following = front_matter[court + 1:court + 1 + CATCHWORD_WINDOW]
        return not any(CATCHWORD_DASH.search(line.text) for line in following)
    return True
