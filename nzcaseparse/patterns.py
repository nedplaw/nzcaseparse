"""Text patterns used by more than one stage."""
from __future__ import annotations

import re
from typing import Optional

# "[47]" at the start of a line. One to three digits, so "[2016] NZCA 18" is not a marker.
PARA_MARKER = re.compile(r"^\[(\d{1,3})\]")

# The label above the firms at the end of a judgment. Group 1 is any text after it.
SOLICITORS_LABEL = re.compile(r"^\s*Solicitors?(?:\s*/\s*Counsel)?\s*(?::|$)\s*(.*)$", re.I)

_ONE_TO_THREE_DIGITS = re.compile(r"^(\d{1,3})$")
_FOUR_DIGITS = re.compile(r"^(\d{4})$")
_YEARS = range(1900, 2100)


def footnote_number(text: str) -> Optional[int]:
    """The footnote number `text` reads as: one to three digits, or four digits
    unless they could be a year (1900 to 2099). None otherwise."""
    text = text.strip()
    match = _ONE_TO_THREE_DIGITS.match(text) or _FOUR_DIGITS.match(text)
    if not match or (len(text) == 4 and int(text) in _YEARS):
        return None
    return int(text)
