"""Recognises one row of a reasons index: the judges who wrote a block of reasons, and the paragraph it starts at."""
from __future__ import annotations

import re

from .patterns import DOT_LEADER_TAIL, JUDGE_SUFFIXES

# "Glazebrook J [183]", or a range, "Glazebrook J [1]-[64]" (the first paragraph is the row's).
_ROW = re.compile(r"^(.*?)\s*\[(\d{1,4})\](?:\s*[-–]\s*\[\d{1,4}\])?$")
_JUDGE_SEPARATOR = re.compile(r",\s*|\s+and\s+", re.I)
_SUMMARY_OR_APPENDIX = re.compile(r"^(?:summary\s+of\s+reasons|appendix)$", re.I)
_TRAILING_PARENTHETICAL = re.compile(r"\s*\([^)]*\)$")  # "(dissenting)"


def match_reasons_index_entry(text: str) -> tuple[list[str], str] | None:
    """A reasons-index row: a mixed-case judges list and a paragraph bracket, as ("Winkelmann CJ, Ellen France
    and Williams JJ [1]"). Returns (the judges, the paragraph), or None.

    The last name must end in a judge suffix, which is what tells the row from other furniture of the index
    (a "Para No" header). A "Summary of Reasons [1]" or "Appendix [87]" row is taken whole, with no suffix."""
    match = _ROW.match(text.strip())
    if not match:
        return None
    names, paragraph = DOT_LEADER_TAIL.sub("", match.group(1)).strip(), match.group(2)
    if _SUMMARY_OR_APPENDIX.match(names):
        return [names], paragraph
    judges = [part.strip() for part in _JUDGE_SEPARATOR.split(names) if part.strip()]
    if not judges:
        return None
    # A dissenting block's row can carry a parenthetical after the suffix. It is left out of the suffix test
    # only; the judge keeps it.
    last_words = _TRAILING_PARENTHETICAL.sub("", judges[-1]).split()
    if not last_words or last_words[-1] not in JUDGE_SUFFIXES:
        return None
    return judges, paragraph
