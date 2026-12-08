"""The document's body lines in reading order, with footnote markers and page furniture taken out."""
from __future__ import annotations

import re
from dataclasses import replace

from .calibrate import Thresholds
from .elements import Document, Element, is_bold, is_italic
from .footnote_lines import leads_a_row
from .footnote_markers import PUNCTUATION_FUSED_NUMBER, is_unit_exponent
from .gutter_column import GutterColumn, calibrate_gutter_column, strip_gutter_column
from .layout import Line, merge_split_pinpoint_rows
from .page_regions import split_page_regions
from .running_footer import running_footer_span_ids

_RAISED_BY = 1.5  # pt: a marker's foot sits at least this far above the foot of the rest of its line
_SECTION_NUMBER_INDENT = 25.0  # pt right of the page's text margin at which a lone number is a section number
_MARGIN_LINE_MIN_LENGTH = 20  # characters: a line this long is text, so its left edge is the page's margin
_BRACKETED_MARKER = re.compile(r"\[\d{1,3}\]")
_YEAR = re.compile(r"1[89]\d\d|20\d\d")


def body_lines(doc: Document, thresholds: Thresholds,
               reclaimed_lines: dict[int, list[Line]] | None = None) -> list[Line]:
    """Every page's body lines in reading order. `reclaimed_lines` (page number to lines) are lines the footnote stage
    handed back as body, merged into their page in reading order. Footnote markers, and a number fused to the
    punctuation before it, are cut out of the lines, so paragraph text holds the words only."""
    reclaimed_lines = reclaimed_lines or {}
    footer_ids = running_footer_span_ids(doc)
    column = calibrate_gutter_column(doc)
    lines: list[Line] = []
    for page in doc.pages:
        elements = [e for e in doc.page_elements(page.number) if id(e) not in footer_ids]
        body = split_page_regions(elements, thresholds.apparatus_ceiling, page.footnote_rule_top)[1]
        page_lines = sorted(body + reclaimed_lines.get(page.number, []), key=lambda line: line.top)
        page_lines = merge_split_pinpoint_rows(page_lines)
        for line in page_lines:
            if _is_stray_number(line, page_lines, column):
                continue
            line = strip_gutter_column(line, column)
            kept = [_without_fused_marker(e, thresholds) for e in line.elements
                    if not (_is_marker_token(e, thresholds) and _is_raised_digit(e, line))]
            if kept:
                lines.append(Line(page=line.page, elements=kept))
    return lines


def _is_stray_number(line: Line, page_lines: list[Line], column: GutterColumn) -> bool:
    """A line that is only a bare number and is neither a section number nor a year set in italic or bold: a page
    number or a margin digit, never prose."""
    return (_is_lone_number(line) and not leads_a_row(line, page_lines)
            and not _is_indented_section_number(line, page_lines, column))


def _is_lone_number(line: Line) -> bool:
    """A line of one bare integer, except a year set in italic or bold (the wrapped tail of a heading)."""
    if len(line.elements) != 1 or not line.elements[0].text.strip().isdigit():
        return False
    element = line.elements[0]
    return not (_YEAR.fullmatch(element.text.strip()) and (is_italic(element) or is_bold(element)))


def _is_indented_section_number(line: Line, page_lines: list[Line], column: GutterColumn) -> bool:
    """A lone number set in from the page's text margin: a quoted rule or section number printed above its sub-items.
    The margin is the left edge of the page's other lines of text. Not in a document with a column of numbers, where
    such a number is part of the column."""
    if column.left or column.right:
        return False
    margin = min((other.x0 for other in page_lines
                  if other is not line and len(other.text.strip()) > _MARGIN_LINE_MIN_LENGTH), default=None)
    return margin is not None and line.x0 >= margin + _SECTION_NUMBER_INDENT


def _is_marker_token(element: Element, thresholds: Thresholds) -> bool:
    """A bare or bracketed number of marker size. A bracketed one raised in a block quote is a marker too."""
    text = element.text.strip()
    return bool((text.isdigit() or _BRACKETED_MARKER.fullmatch(text)) and element.size
                and element.size <= thresholds.superscript_ceiling)


def _is_raised_digit(element: Element, line: Line) -> bool:
    """True for a footnote marker, false for a subscript digit ("CO2"), a square-metre exponent, or a small-print
    paragraph number opening its line. A marker alone on its line counts as raised."""
    others = [other for other in line.elements if other is not element]
    if not others:
        return True
    if element.text.strip().startswith("[") and line.elements[0] is element:
        return False
    index = line.elements.index(element)
    if index and is_unit_exponent(element.text.strip(), line.elements[index - 1]):
        return False
    return bool(element.superscript) or element.bottom < max(other.bottom for other in others) - _RAISED_BY


def _without_fused_marker(element: Element, thresholds: Thresholds) -> Element:
    """A closing quote or full stop fused with the raised number (".71") keeps its punctuation and loses the number."""
    if element.superscript is True and element.size and element.size <= thresholds.superscript_ceiling:
        fused = PUNCTUATION_FUSED_NUMBER.match(element.text.strip())
        if fused:
            return replace(element, text=element.text.strip()[:fused.start(1)].rstrip())
    return element
