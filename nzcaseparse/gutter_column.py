"""A column of bare numbers printed down the side of the text (line numbers), found and cut from the lines.

Originally built for law report PDFs, but included because [2015] NZSC 68 has a column of zeros down its right margin."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from .elements import Document, Element
from .layout import Line, group_lines

_COLUMN_TOLERANCE = 4.0  # pt either side of the column's x: rendering jitter, not a second column
_MIN_OCCURRENCES = 3  # a single coincidental match is not a column
_MIN_GAP = 8.0  # pt between the number and the text beside it: a column number is set off from its line
_PAGES_SCANNED = 3
_STEP = 5  # a column prints every fifth number (0 included)
_BARE_NUMBER = re.compile(r"\d{1,3}")


@dataclass(frozen=True)
class GutterColumn:
    """The x-range of a left and a right column of numbers, each None when the document has none."""
    left: tuple[float, float] | None = None
    right: tuple[float, float] | None = None


def calibrate_gutter_column(doc: Document) -> GutterColumn:
    """Look for a bare multiple of 5, set off from its line by `_MIN_GAP`, at one x on at least three lines of the
    first three pages, at the left and at the right end of a line."""
    left_xs: list[float] = []
    right_xs: list[float] = []
    for page in doc.pages[:_PAGES_SCANNED]:
        for line in group_lines(doc.page_elements(page.number)):
            elements = line.elements
            if len(elements) < 2:
                continue
            if _is_column_number(elements[0].text) and elements[1].x0 - elements[0].x1 >= _MIN_GAP:
                left_xs.append(round(elements[0].x0, 0))
            if _is_column_number(elements[-1].text) and elements[-1].x0 - elements[-2].x1 >= _MIN_GAP:
                right_xs.append(round(elements[-1].x0, 0))
    return GutterColumn(left=_commonest_range(left_xs), right=_commonest_range(right_xs))


def strip_gutter_column(line: Line, column: GutterColumn) -> Line:
    """The line without a first and a last span that is a bare number of one to three digits inside the column's
    x-range (any number there, not only a multiple of 5). A line of one span is never stripped."""
    elements = list(line.elements)
    if len(elements) > 1 and _in_column(elements[0], column.left):
        elements = elements[1:]
    if len(elements) > 1 and _in_column(elements[-1], column.right):
        elements = elements[:-1]
    if len(elements) == len(line.elements):
        return line
    return Line(page=line.page, elements=elements)


def _is_column_number(text: str) -> bool:
    stripped = text.strip()
    return bool(_BARE_NUMBER.fullmatch(stripped)) and int(stripped) % _STEP == 0


def _in_column(element: Element, x_range: tuple[float, float] | None) -> bool:
    return bool(x_range) and bool(_BARE_NUMBER.fullmatch(element.text.strip())) and x_range[0] <= element.x0 <= x_range[1]


def _commonest_range(xs: list[float]) -> tuple[float, float] | None:
    if not xs:
        return None
    x, count = Counter(xs).most_common(1)[0]
    if count < _MIN_OCCURRENCES:
        return None
    return (x - _COLUMN_TOLERANCE, x + _COLUMN_TOLERANCE)
