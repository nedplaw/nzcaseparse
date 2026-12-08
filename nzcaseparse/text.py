"""Turning spans and physical lines back into text."""
from __future__ import annotations

import re

from .elements import Element

_SPACE_GAP_EM = 0.15  # gap, as a fraction of font size, that reads as a word space


def join_spans(elements: list[Element]) -> str:
    """Join spans, given in reading order, into text. Spans on different
    physical lines are separated by "\\n"."""
    parts: list[str] = []
    previous: Element | None = None
    for element in elements:
        if previous is not None:
            parts.append(_separator(previous, element))
        parts.append(element.text)
        previous = element
    return "".join(parts)


def dehyphenate(text: str) -> str:
    """Remove a line break after a hyphen, keeping the hyphen. Lines must be
    joined with "\\n" for this to see the break."""
    return re.sub(r"(\w)-[ \t]*\n\s*(?=\w)", r"\1-", text)


def _separator(before: Element, after: Element) -> str:
    if before.text[-1:].isspace() or after.text[:1].isspace():
        return ""
    if _starts_new_line(before, after):
        return "\n"
    if before.space_after or after.space_before:
        return " "
    size = max(before.size or 0.0, after.size or 0.0) or 10.0
    return " " if after.x0 - before.x1 > _SPACE_GAP_EM * size else ""


def _starts_new_line(before: Element, after: Element) -> bool:
    """True if `after` is on a new page, left of `before`, or vertically outside
    `before`'s own row (judged by `after`'s centre)."""
    centre = (after.top + after.bottom) / 2
    return after.page != before.page or after.x0 < before.x0 or not before.top <= centre <= before.bottom
