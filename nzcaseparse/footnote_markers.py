"""In-text footnote markers: the raised numbers in the body of a page, each with the word it follows."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .calibrate import Thresholds
from .elements import BBox, Document, Element
from .layout import Line
from .page_regions import split_page_regions
from .patterns import footnote_number

PUNCTUATION_FUSED_NUMBER = re.compile(r"^[.,;:”’\")\]]+\s*(\d{1,3})$")
_BRACKETED_NUMBER = re.compile(r"^\[(\d{1,3})\]$")
_UNIT_EXPONENT_ANCHOR = re.compile(
    r"(?:(?:\d[\d,]*(?:\.\d+)?|million|thousand|[(/]|\bper)\s*[kc]?m|^m)$", re.I)
_FRACTION_SLASHES = ("/", "⁄")
_RAISED_BY = 1.5  # pt: a raised marker's foot sits at least this far above the line's baseline


@dataclass
class Marker:
    id: str
    number: int
    page: int
    marker_bbox: BBox
    anchor_bbox: BBox | None  # box of the text run the marker follows
    paragraph: str | None = None  # number of the paragraph it falls in
    char_offset: int | None = None  # offset in that paragraph's text
    anchor_text: str | None = None  # the text run the marker follows


def detect_markers(doc: Document, thresholds: Thresholds) -> list[Marker]:
    """Every in-text footnote marker in the document, in page and reading order, ids m1, m2, ..."""
    markers: list[Marker] = []
    for page in doc.pages:
        leading, body_lines, _ = split_page_regions(
            doc.page_elements(page.number), thresholds.apparatus_ceiling, page.footnote_rule_top)
        _add_markers_of_leading_lines(leading, page.number, thresholds, markers)
        for line_index, line in enumerate(body_lines):
            for element_index, element in enumerate(line.elements):
                marker = _read_marker(line, element_index, line_index, body_lines, thresholds)
                if marker is not None:
                    number, anchor = marker
                    markers.append(Marker(
                        id=f"m{len(markers) + 1}", number=number, page=page.number, marker_bbox=element.bbox,
                        anchor_bbox=anchor.bbox if anchor else None, anchor_text=anchor.text if anchor else None))
    return markers


def _add_markers_of_leading_lines(leading: list[Line], page_number: int, thresholds: Thresholds,
                                  markers: list[Marker]) -> None:
    """A leading line of nothing but raised numbers is markers whose sentence has gone (an appendix title split off
    around its marker): apparatus-sized, it heads the page's leading region, which is otherwise dropped."""
    for line in leading:
        if line.elements and all(element.superscript is True and footnote_number(element.text) is not None
                                 and thresholds.is_marker_size(element.size) for element in line.elements):
            for element in line.elements:
                markers.append(Marker(id=f"m{len(markers) + 1}", number=footnote_number(element.text),
                                      page=page_number, marker_bbox=element.bbox, anchor_bbox=None, anchor_text=None))


def _marker_digits(line: Line, element_index: int) -> str | None:
    """The digits of the number printed in `line.elements[element_index]` when it reads as a marker: a bare number,
    a number fused to the sentence's full stop in the same raised run (".71"), or a bracketed number that follows a
    word ("document:[59]"). A bracketed number opening its line is a quoted paragraph number, never a marker."""
    element = line.elements[element_index]
    if footnote_number(element.text) is not None:
        return element.text.strip()
    if element.superscript is True:
        fused = PUNCTUATION_FUSED_NUMBER.match(element.text)
        if fused:
            return fused.group(1)
    if anchor_element(line, element_index) is not None:
        bracketed = _BRACKETED_NUMBER.match(element.text)
        if bracketed:
            return bracketed.group(1)
    return None


def _read_marker(line: Line, element_index: int, line_index: int, body_lines: list[Line],
                 thresholds: Thresholds) -> tuple[int, Element | None] | None:
    """The number and anchor of the marker at `line.elements[element_index]`, or None when it is not one."""
    element = line.elements[element_index]
    digits = _marker_digits(line, element_index)
    if digits is None or not thresholds.is_marker_size(element.size) or int(digits) == 0:
        return None  # a "0" is a subscript ("P0"), never footnote 0
    raised = element.superscript is True or is_raised(element, line)
    if not raised and not _is_lone_marker_row(line, line_index, body_lines):
        return None
    anchor = anchor_element(line, element_index)
    if anchor is None and line_index > 0:
        anchor = last_word(body_lines[line_index - 1])  # the marker opens its line: it follows the line above
    if is_unit_exponent(digits, anchor):
        return None
    following = line.elements[element_index + 1].text.lstrip() if element_index + 1 < len(line.elements) else ""
    if following.startswith(_FRACTION_SLASHES) or (anchor is not None and anchor.text.rstrip().endswith(_FRACTION_SLASHES)):
        return None  # a fraction's numerator or denominator
    return int(digits), anchor


def _is_lone_marker_row(line: Line, line_index: int, body_lines: list[Line]) -> bool:
    """A row holding only a marker-sized number, directly under a body line. The extractor will not call a lone
    span superscript, and `is_raised` has no other span on the row to measure against."""
    if line_index == 0 or len(line.elements) != 1:
        return False
    previous = body_lines[line_index - 1]
    if previous.page != line.page:
        return False
    pitch = previous.bbox[3] - previous.bbox[1]
    gap = line.bbox[1] - previous.bbox[3]
    return pitch > 0 and 0 <= gap <= pitch and line.bbox[3] - line.bbox[1] < pitch * 0.8


def is_raised(element: Element, line: Line) -> bool:
    """True if the span's foot sits clearly above the line's baseline (a subscript's sits on it)."""
    others = [other for other in line.elements if other is not element]
    if not others:
        return False
    return element.bottom < max(other.bottom for other in others) - _RAISED_BY


def is_unit_exponent(digits: str, anchor: Element | None) -> bool:
    """A raised 2 or 3 right after a bare unit "m" is a squared or cubed metre, not a footnote."""
    if digits not in ("2", "3") or anchor is None:
        return False
    return bool(_UNIT_EXPONENT_ANCHOR.search(anchor.text.rstrip()))


def anchor_element(line: Line, element_index: int) -> Element | None:
    """The span with text immediately before `line.elements[element_index]`. A span is a same-style run, so this can
    be a whole clause, which still lands right before the marker."""
    for earlier in reversed(line.elements[:element_index]):
        if earlier.text.strip():
            return earlier
    return None


def last_word(line: Line) -> Element | None:
    for element in reversed(line.elements):
        if element.text.strip():
            return element
    return None
