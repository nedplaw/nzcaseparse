"""Which court and date a judgment is, which tier that puts it in, and the verification status."""
from __future__ import annotations

import json
import re
from datetime import date
from importlib.resources import files
from typing import Optional

from .model import CheckResult

NEUTRAL_CITATION = re.compile(r"\[(\d{4})\]\s*(NZSC|NZCA|NZHC)\s*\d+")
COURT_NAMES = (("SUPREME COURT", "NZSC"), ("COURT OF APPEAL", "NZCA"), ("HIGH COURT", "NZHC"))
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december")
JUDGMENT_DATE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(MONTHS) + r")\s+(\d{4})\b", re.I)


def court_code(metadata: dict) -> Optional[str]:
    """NZSC, NZCA or NZHC from the neutral citation, else from the court line; None for any other court."""
    match = NEUTRAL_CITATION.search(str(metadata.get("neutral_citation") or ""))
    if match:
        return match.group(2)
    court = str(metadata.get("court") or "").upper()
    for name, code in COURT_NAMES:
        if name in court:
            return code
    return None


def parse_judgment_date(metadata: dict) -> Optional[date]:
    """The first "day Month year" in the judgment date value ("18 February 2016 at 3.00 pm"), or None."""
    match = JUDGMENT_DATE.search(str(metadata.get("judgment_date") or ""))
    if not match:
        return None
    try:
        return date(int(match.group(3)), MONTHS.index(match.group(2).lower()) + 1, int(match.group(1)))
    except ValueError:
        return None


def load_ranges() -> list[dict]:
    """The packaged tier table: one entry per court and date range, with its tier."""
    return json.loads(files("nzcaseparse").joinpath("data/supported_ranges.json").read_text(encoding="utf-8"))["ranges"]


def _range_holding(court: Optional[str], when: date, ranges: list[dict]) -> Optional[dict]:
    """The first of this court's ranges that holds the date, ends included, or None."""
    for entry in ranges:
        start = date.fromisoformat(entry["from"])
        end = date.fromisoformat(entry["to"]) if entry.get("to") else None
        if entry["court"] == court and start <= when and (end is None or when <= end):
            return entry
    return None


def tier_for(court: Optional[str], when: Optional[date], ranges: list[dict]) -> tuple[str, Optional[str]]:
    """The tier and an unsupported code (None when the date is covered). The first range holding the date wins.

    A court with no range is `court_not_recognised`, a date outside all of its ranges `date_out_of_range`.
    A range with `"to": null` is open-ended, so a judgment newer than the corpus keeps its tier. No date
    gives `experimental`; the required-fields check is what flags the missing date."""
    if not any(r["court"] == court for r in ranges):
        return "unsupported", "court_not_recognised"
    if when is None:
        return "experimental", None
    entry = _range_holding(court, when, ranges)
    return (entry["tier"], None) if entry else ("unsupported", "date_out_of_range")


def is_measured(court: Optional[str], when: Optional[date], ranges: list[dict]) -> bool:
    """True when the range holding this judgment records an accuracy sample."""
    entry = _range_holding(court, when, ranges) if when else None
    return bool(entry and entry.get("sample_size"))


def decide_status(tier: str, checks: list[CheckResult], measured: bool) -> str:
    """`flagged` if any check failed, else `verified` for a measured supported range and `checks_passed` for the rest."""
    if any(not c.passed for c in checks):
        return "flagged"
    return "verified" if tier == "supported" and measured else "checks_passed"
