"""A page's lines split into a leading region, the body and a trailing footnote region."""
from __future__ import annotations

import re

from .elements import Element
from .layout import Line, group_lines

_HAS_WORD_CHAR = re.compile(r"\w")
_RULE_TOLERANCE = 1.0  # points above the footnote rule within which a line still counts as under it


def split_page_regions(
    elements: list[Element], apparatus_ceiling: float, rule_top: float | None = None
) -> tuple[list[Line], list[Line], list[Line]]:
    """Split a page's lines into (leading, body, trailing).

    `trailing` is the run of apparatus-sized lines at the page foot (the footnotes), pushed up to the footnote rule
    when the page has one. `leading` is the run of apparatus-sized lines at the top (a block quote carried over).
    A first pass: either region can still hold body text set small."""
    lines = group_lines(elements)
    is_body = [_size_signal(line) > apparatus_ceiling for line in lines]
    bottom = _first_trailing_index(is_body)
    if rule_top is not None:
        rule_index = next((i for i, line in enumerate(lines) if line.top >= rule_top - _RULE_TOLERANCE), len(lines))
        bottom = max(bottom, rule_index)
        if rule_index < len(lines) and not is_body[rule_index]:
            bottom = rule_index
    top = 0
    while top < bottom and not is_body[top]:
        top += 1
    return lines[:top], lines[top:bottom], lines[bottom:]


def _size_signal(line: Line) -> float:
    """The line's largest font size, judged on its word-bearing spans: a footnote's closing full stop set at body size
    must not make the whole line read as body. A line with no word at all uses all its spans."""
    worded = [e for e in line.elements if _HAS_WORD_CHAR.search(e.text)]
    return max((e.size or 0.0) for e in (worded or line.elements))


def _first_trailing_index(is_body: list[bool]) -> int:
    """Index where the run of non-body lines at the end of the page starts."""
    bottom = len(is_body)
    while bottom > 0 and not is_body[bottom - 1]:
        bottom -= 1
    return bottom
