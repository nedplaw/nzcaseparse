"""A line that is only a list of judges' names in capitals: the header of a block of separate reasons."""
from __future__ import annotations

import re

from .patterns import JUDGE_SUFFIXES

_CAPITALS = "A-ZÁÉÍÓÚĀĒĪŌŪ"
JUDGE_LIST_LINE = re.compile(
    r"^(?:Mc|Mac)?[" + _CAPITALS + r"]"
    r"(?:(?<=[ ,])Mc(?=[" + _CAPITALS + r"])|(?<=[ ,])Mac(?=[" + _CAPITALS + r"])"
    r"|(?<=\s)and(?=\s)|[" + _CAPITALS + r" ,'’\-])*$"
)
_PARTY_LINE_LEAD = re.compile(
    r"^(?:BETWEEN|AND|APPLICANTS?|APPELLANTS?|RESPONDENTS?|PLAINTIFFS?|DEFENDANTS?)\b")
_NAME_SEPARATOR = re.compile(r",\s*|\s+(?:AND|and)\s+")


def split_judge_list_line(text: str) -> list[str] | None:
    """The names of a line that is wholly a judge list ("WINKELMANN CJ, ELLEN FRANCE AND WILLIAMS JJ"), still in
    capitals and split on commas and "and"; None for any other line."""
    text = text.strip()
    if not text or not JUDGE_LIST_LINE.match(text) or _PARTY_LINE_LEAD.match(text):
        return None
    parts = [part.strip() for part in _NAME_SEPARATOR.split(text) if part.strip()]
    if not parts:
        return None
    last_words = parts[-1].split()
    if not last_words or last_words[-1] not in JUDGE_SUFFIXES:
        return None
    return parts
