"""Turns the printed lines of a judge list into one string, and that string into one entry per judge."""
from __future__ import annotations

import re

_ENDS_WITH_JUDGE_SUFFIX = re.compile(r"\b(?:CJ|JJ|J|P)$")
_JUDGE_SEPARATOR = re.compile(r",\s*(?:and\s+)?|\s+and\s+")  # a serial comma may come before "and"


def join_court_lines(values: list[str]) -> str:
    """Join the printed lines of the "Court:" value. A line ending in a judge suffix closes that judge, so the next line starts a new one."""
    joined = ""
    for value in (value.strip() for value in values):
        if not value:
            continue
        if not joined:
            joined = value
        elif _ENDS_WITH_JUDGE_SUFFIX.search(joined):
            joined += ", " + value
        else:
            joined += " " + value
    return joined


def split_judges(raw: str) -> list[str]:
    """Split a judge list ("Elias CJ, Tipping J and McGrath J") into one entry per judge, each keeping its suffix."""
    parts = _JUDGE_SEPARATOR.split(raw.strip().rstrip("."))
    return [part.strip() for part in parts if part.strip()]
