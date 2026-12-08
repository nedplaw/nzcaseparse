"""Tests on the printed lines of a table of contents: where one opens, what a row's pinpoint is, and whether a line
continues the row above it."""
from __future__ import annotations

import re
from typing import Literal

from ..elements import Element, is_bold, is_italic
from ..layout import Line
from .patterns import TOC_COLUMN_HEADER, TOC_ENTRY_NUMBER, TOC_ENTRY_NUMBER_FUSED
from .reasons_index_entry import match_reasons_index_entry

_LOOKAHEAD = 4  # rows after a "Contents" heading within which a pinpoint row must appear
_HEADLESS_LOOKAHEAD = 3  # lines after a first "[1]" row within which the next pinpoint row must appear
_PINPOINT_COLUMN_START = 0.6  # a lone pinpoint sits in the right-hand column, past this share of the page width
_OPENING_QUOTES = "“‘\"'"
_SUB_ITEM_PREFIX = re.compile(r"^\(?[a-z]\)|^\(?(?:i{1,3}|iv|v|vi{0,3}|ix|x)\)|^\(?\d{1,2}\)", re.I)
_REASONS_ROW = re.compile(r"^Reasons?\b", re.I)

Opening = Literal["heading", "row"]


def row_pinpoint(line: Line) -> str | None:
    """The paragraph number a row closes on: a separate last "[n]" span, or "[n]" at the end of the line's text with
    something before it."""
    if len(line.elements) >= 2:
        match = TOC_ENTRY_NUMBER.match(line.elements[-1].text.strip())
        if match:
            return match.group(1)
    match = TOC_ENTRY_NUMBER_FUSED.search(line.text)
    return match.group(1) if match and line.text[:match.start()].strip() else None


def lone_pinpoint(line: Line, page_width: float) -> str | None:
    """A row's "[n]" printed alone on a line in the pinpoint column, just above its heading."""
    if len(line.elements) != 1:
        return None
    match = TOC_ENTRY_NUMBER.match(line.text)
    if not match or line.elements[0].x0 < page_width * _PINPOINT_COLUMN_START:
        return None
    return match.group(1)


def is_all_caps_line(text: str) -> bool:
    """True when the line has at least three letters and all of them are capitals."""
    letters = [char for char in text if char.isalpha()]
    return len(letters) >= 3 and all(char.isupper() for char in letters)


def _line_style(elements: list[Element]) -> tuple[bool, bool] | None:
    """(bold, italic) when every word-bearing span shares it, None for a mixed line."""
    styles = {(is_bold(e), is_italic(e)) for e in elements if any(char.isalpha() for char in e.text)}
    return styles.pop() if len(styles) == 1 else None


def is_part_heading_apart(previous_line: Line, next_elements: list[Element], next_text: str) -> bool:
    """True when an unnumbered line is a part heading of its own, not the wrapped first line of the numbered row
    below it. A wrapped heading keeps its case and style across the break; a part heading over its first sub-row
    changes one of them."""
    if is_all_caps_line(previous_line.text) and not is_all_caps_line(next_text):
        return True
    previous_style, next_style = _line_style(previous_line.elements), _line_style(next_elements)
    return previous_style is not None and next_style is not None and previous_style != next_style


def looks_like_continuation(text: str) -> bool:
    """True when the line's first letter is lower case: a wrapped continuation, since every real heading opens in
    title case or on a quotation mark. Not a lettered or numbered sub-item ("(a)"), and not a line that opens on a
    quotation mark (some contents entries are lower-case quoted excerpts, each its own entry)."""
    if _SUB_ITEM_PREFIX.match(text) or (text and text[0] in _OPENING_QUOTES):
        return False
    for char in text:
        if char.isalpha():
            return char.islower()
    return False


def closes_open_bracket(text: str, next_text: str) -> bool:
    """True when `text` ends inside an unclosed "(" and `next_text` closes it: "... Arnold JJ (given by" over
    "Glazebrook J)". The second line opens in capitals, so it is not a lower-case continuation."""
    return text.count("(") > text.count(")") and next_text.count(")") > next_text.count("(")


def opens_toc(page_lines: list[Line], index: int, have_entries: bool, page_width: float) -> Opening | None:
    """How a table of contents that has not started opens at `page_lines[index]`: "heading" for a heading line to
    skip, "row" for a headless one whose first row is this line, None otherwise.

    The judges' index can print under the same headings, so a judges-list row after the heading means it is not a
    table of contents."""
    text = page_lines[index].text
    following = page_lines[index + 1:index + 1 + _LOOKAHEAD]
    if text.upper().replace(" ", "").startswith("TABLEOFCONTENTS"):
        rows = [line for line in following if row_pinpoint(line)]
        if rows and match_reasons_index_entry(rows[0].text) and not _REASONS_ROW.match(rows[0].text):
            return None
        return "heading"
    if text.lower() == "contents":
        return "heading" if any(row_pinpoint(l) or lone_pinpoint(l, page_width) for l in following) else None
    if TOC_COLUMN_HEADER.match(text) or text.lower() == "para":
        rows = [line for line in following if row_pinpoint(line)]
        if rows and not match_reasons_index_entry(rows[0].text):
            return "heading"
    return None if have_entries else _headless_opening(page_lines, index, page_width)


def _headless_opening(page_lines: list[Line], index: int, page_width: float) -> Opening | None:
    """"row" when this line, or the capitals part heading above it, is a "[1]" row and the next pinpoint row within
    three lines points further on. A body sentence that happens to end on a separate "[1]" never has the second."""
    first = index if row_pinpoint(page_lines[index]) else index + 1
    if first != index and not is_all_caps_line(page_lines[index].text):
        return None
    if first >= len(page_lines) or row_pinpoint(page_lines[first]) != "1":
        return None
    following = next((n for n in map(row_pinpoint, page_lines[first + 1:first + 1 + _HEADLESS_LOOKAHEAD]) if n), None)
    return "row" if following and int(following) > 1 else None
