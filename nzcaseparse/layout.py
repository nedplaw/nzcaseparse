"""Grouping spans into the lines printed on a page."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .elements import BBox, Element, bbox_union, is_bold
from .text import join_spans

LINE_TOLERANCE = 2.5  # points; spans whose tops are this close to a row's first span are on that row
_BASELINE_TOLERANCE = 1.5
_SAME_LINE_OVERLAP_SHARE = 0.6
_INLINE_GAP = 8.0  # points
_HORIZONTAL_OVERLAP_MARGIN = 1.5
_SUBSCRIPT_MAX_CHARS = 10
CONTINUATION_GAP_RATIO = 1.8  # a gap above this many font sizes, top to top, starts a new value
_SOLO_BRACKET_NUMBER = re.compile(r"^\[(\d+)\]$")
_SPLIT_ROW_TOLERANCE = 4.0  # points; a pinpoint column can sit this far off its heading's baseline


@dataclass
class Line:
    page: int
    elements: list[Element]

    @property
    def top(self) -> float:
        return min(e.top for e in self.elements)

    @property
    def bbox(self) -> BBox:
        return bbox_union([e.bbox for e in self.elements])

    @property
    def text(self) -> str:
        """The line's text, stripped. A line built from two physical rows reads with a space between them."""
        return join_spans(self.elements).replace("\n", " ").strip()

    @property
    def x0(self) -> float:
        return min(e.x0 for e in self.elements)

    @property
    def is_bold(self) -> bool:
        """True when every span on the line is bold."""
        return bool(self.elements) and all(is_bold(e) for e in self.elements)


def group_lines(elements: list[Element]) -> list[Line]:
    """Cluster one page's spans into lines, top to bottom, each left to right."""
    rows = _rows_by_top(elements)
    rows = _merge_same_baseline(_reclaim_subscript_rows(rows))
    return [Line(page=row[0].page, elements=sorted(row, key=lambda e: e.x0)) for row in rows]


def continues(previous: Line, line: Line) -> bool:
    """True when `line` can be the next printed line of the value `previous` ends.

    It is on the same page and no more than `CONTINUATION_GAP_RATIO` font sizes below `previous`."""
    if line.page != previous.page:
        return False
    size = max((e.size or 0.0) for e in previous.elements) if previous.elements else 0.0
    return not (size > 0 and line.top - previous.top > size * CONTINUATION_GAP_RATIO)


def _rows_by_top(elements: list[Element]) -> list[list[Element]]:
    """Each span joins the open row if its top is within `LINE_TOLERANCE` of the
    row's first span, so a long staircase of close tops cannot drift into one row."""
    rows: list[list[Element]] = []
    for e in sorted(elements, key=lambda e: e.top):
        if rows and abs(e.top - rows[-1][0].top) <= LINE_TOLERANCE:
            rows[-1].append(e)
        else:
            rows.append([e])
    return rows


def _reclaim_subscript_rows(rows: list[list[Element]]) -> list[list[Element]]:
    merged: list[list[Element]] = []
    for row in rows:
        if merged and _is_subscript_row(row, merged[-1]):
            merged[-1].extend(row)
        else:
            merged.append(row)
    return merged


def _is_subscript_row(row: list[Element], previous: list[Element]) -> bool:
    """A row of short, smaller spans whose vertical extent overlaps the row before it."""
    if any(len(e.text) > _SUBSCRIPT_MAX_CHARS for e in row):
        return False
    if not _largest_size(row) < _largest_size(previous):
        return False
    row_top, row_bottom = _row_extent(row)
    previous_top, previous_bottom = _row_extent(previous)
    return row_top < previous_bottom and row_bottom > previous_top


def _merge_same_baseline(rows: list[list[Element]]) -> list[list[Element]]:
    merged: list[list[Element]] = []
    for row in rows:
        previous = merged[-1] if merged else None
        if previous is not None and _same_printed_line(row, previous) and not _overlap_horizontally(row, previous):
            previous.extend(row)
        else:
            merged.append(row)
    return merged


def _same_printed_line(a: list[Element], b: list[Element]) -> bool:
    """Same baseline, or vertical extents overlapping by 60% of the shorter row
    with a span of one touching a span of the other (an italic name set a point high)."""
    if abs(_baseline(a) - _baseline(b)) <= _BASELINE_TOLERANCE:
        return True
    (a_top, a_bottom), (b_top, b_bottom) = _row_extent(a), _row_extent(b)
    overlap = min(a_bottom, b_bottom) - max(a_top, b_top)
    if overlap < _SAME_LINE_OVERLAP_SHARE * min(a_bottom - a_top, b_bottom - b_top):
        return False
    gap = min(max(y.x0 - x.x1, x.x0 - y.x1) for x in a for y in b)
    return gap <= _INLINE_GAP


def _overlap_horizontally(a: list[Element], b: list[Element]) -> bool:
    margin = _HORIZONTAL_OVERLAP_MARGIN
    return any(x.x0 < y.x1 - margin and y.x0 < x.x1 - margin for x in a for y in b)


def _row_extent(row: list[Element]) -> tuple[float, float]:
    return min(e.top for e in row), max(e.bottom for e in row)


def _largest_size(row: list[Element]) -> float:
    return max((e.size or 0.0) for e in row)


def _baseline(row: list[Element]) -> float:
    biggest = _largest_size(row)
    return max(e.bottom for e in row if (e.size or 0.0) >= biggest - 0.01)


def merge_split_pinpoint_rows(page_lines: list[Line], tolerance: float = _SPLIT_ROW_TOLERANCE) -> list[Line]:
    """Merge a line that is only a "[n]" back into the line beside it that has no pinpoint of its own.

    A right-aligned pinpoint column can sit a few points off its heading's baseline, so grouping leaves the "[n]" as
    a line of its own, which would read as a paragraph marker. The partner is the line above or, failing that, below
    it, within `tolerance` points vertically. No other pair is touched."""
    merged_lines: list[Line] = []
    used: set[int] = set()
    for index, line in enumerate(page_lines):
        if index in used:
            continue
        partner_index = _pinpoint_partner(page_lines, index, used, tolerance) if _is_lone_pinpoint(line) else None
        if partner_index is None:
            merged_lines.append(line)
            continue
        partner = page_lines[partner_index]
        merged = Line(page=line.page, elements=list(partner.elements) + list(line.elements))
        used.update((index, partner_index))
        if partner_index < index:
            position = next(k for k in range(len(merged_lines) - 1, -1, -1) if merged_lines[k] is partner)
            merged_lines[position] = merged
        else:
            merged_lines.append(merged)
    return merged_lines


def _is_lone_pinpoint(line: Line) -> bool:
    return len(line.elements) == 1 and bool(_SOLO_BRACKET_NUMBER.match(line.text))


def _pinpoint_partner(page_lines: list[Line], index: int, used: set[int], tolerance: float) -> int | None:
    line = page_lines[index]
    for candidate in (index - 1, index + 1):
        if 0 <= candidate < len(page_lines) and candidate not in used:
            other = page_lines[candidate]
            if (other.text and not _SOLO_BRACKET_NUMBER.match(other.elements[-1].text.strip())
                    and abs(other.top - line.top) <= tolerance):
                return candidate
    return None
