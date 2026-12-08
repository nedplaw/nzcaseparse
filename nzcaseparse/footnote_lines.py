"""Tests on the printed lines of a page's footnote region, used when the footnotes are cut into blocks."""
from __future__ import annotations

from .calibrate import Thresholds
from .elements import Document
from .layout import Line
from .page_regions import split_page_regions
from .patterns import PARA_MARKER, SOLICITORS_LABEL, footnote_number
from .solicitor_trailer import COPY_TO

FOOTNOTE_INDENT_TOLERANCE = 15.0  # pt right of the body margin within which a number still opens a footnote
_NO_MARGIN_SLACK = 6.0  # pt right of the region's own left edge, when the document has no body margin to use
_PAGE_NUMBER_MAX_DIGITS = 3
_PAGE_NUMBER_RIGHT_FROM = 0.7  # share of the page width: a bare number from here rightwards is a page number
_PAGE_NUMBER_CENTRE_BAND = 0.1  # share of the page width either side of the centre
_ROW_TOLERANCE = 4.0  # pt: a number and a heading this close in height share a row
_ROW_GAP_MAX = 40.0  # pt between the number's right edge and the heading's left edge
_MIN_OVERLAP_OF_HEIGHT = 0.5  # share of the shorter line's height two pieces of one split line must overlap by


def first_numbered_line(region_lines: list[Line], body_left: float | None) -> int:
    """Index of the first line that opens with a footnote number at the left margin (see `number_limit`), or the number
    of lines when none does."""
    if not region_lines:
        return 0
    limit = number_limit(body_left, min(line.x0 for line in region_lines))
    for index, line in enumerate(region_lines):
        first = line.elements[0]
        if footnote_number(first.text) is not None and first.x0 <= limit:
            return index
    return len(region_lines)


def number_limit(body_left: float | None, region_left: float) -> float:
    """The furthest right a footnote number may start: the body margin plus `FOOTNOTE_INDENT_TOLERANCE`, or, with no
    body margin, the region's own left edge plus a small slack."""
    if body_left is not None:
        return body_left + FOOTNOTE_INDENT_TOLERANCE
    return region_left + _NO_MARGIN_SLACK


def document_body_left(doc: Document, thresholds: Thresholds) -> float | None:
    """The left edge of the leftmost body line that opens with a paragraph marker, or None when no body line does."""
    xs = [line.x0
          for page in doc.pages
          for line in split_page_regions(doc.page_elements(page.number), thresholds.apparatus_ceiling)[1]
          if PARA_MARKER.match(line.text.strip())]
    return min(xs) if xs else None


def is_lone_page_number(line: Line) -> bool:
    """True for a line of one bare number: a printed page number or a margin digit, never quote text."""
    return len(line.elements) == 1 and footnote_number(line.elements[0].text) is not None


def leads_a_row(line: Line, page_lines: list[Line]) -> bool:
    """True when another line starts just right of this one on the same row: a section number set apart from its
    heading ("6" and "Interpretation consistent with ...")."""
    return any(other is not line and abs(other.top - line.top) < _ROW_TOLERANCE
               and 0 <= other.x0 - line.bbox[2] < _ROW_GAP_MAX
               for other in page_lines)


def strip_page_number(lines: list[Line], page_width: float) -> list[Line]:
    """`lines` without a last line that is only a bare number printed at the right edge or centred: the page number
    under the footnotes, which would otherwise be appended to the last footnote."""
    if not lines:
        return lines
    last = lines[-1]
    text = last.text.strip()
    if len(last.elements) == 1 and text.isdigit() and len(text) <= _PAGE_NUMBER_MAX_DIGITS:
        centre = (last.x0 + last.bbox[2]) / 2
        if (last.x0 >= page_width * _PAGE_NUMBER_RIGHT_FROM
                or abs(centre - page_width / 2) <= page_width * _PAGE_NUMBER_CENTRE_BAND):
            return lines[:-1]
    return lines


def looks_like_trailer(lines: list[Line]) -> bool:
    """True when a region with no footnote numbers opens like the solicitors trailer ("Solicitors: ..." or
    "Copy to: ..."). Anything else of that size with no number is a block quote."""
    if not lines:
        return False
    first = lines[0].text.strip()
    return bool(SOLICITORS_LABEL.match(first) or COPY_TO.match(first))


def rejoin_raised_footnote_openings(lines: list[Line]) -> list[Line]:
    """`lines` with a footnote's opening run put back on its numbered line, when grouping split it off because it
    sits higher. A line with no number is merged into the numbered line right after it, when the two are on one page,
    overlap vertically by half the shorter height or more, and sit side by side."""
    out: list[Line] = []
    index = 0
    while index < len(lines):
        current = lines[index]
        following = lines[index + 1] if index + 1 < len(lines) else None
        if following is not None and _is_split_opening(current, following):
            out.append(Line(page=current.page, elements=sorted(current.elements + following.elements,
                                                               key=lambda e: e.x0)))
            index += 2
        else:
            out.append(current)
            index += 1
    return out


def _is_split_opening(current: Line, following: Line) -> bool:
    if (current.page != following.page or not current.elements or not following.elements
            or footnote_number(current.elements[0].text) is not None
            or footnote_number(following.elements[0].text) is None):
        return False
    overlap = min(current.bbox[3], following.bbox[3]) - max(current.bbox[1], following.bbox[1])
    height = min(current.bbox[3] - current.bbox[1], following.bbox[3] - following.bbox[1])
    side_by_side = not any(a.x0 < b.x1 and b.x0 < a.x1 for a in current.elements for b in following.elements)
    return height > 0 and overlap >= _MIN_OVERLAP_OF_HEIGHT * height and side_by_side
