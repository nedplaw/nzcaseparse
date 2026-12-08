"""The running footer: which spans of a page make up the case name and citation printed at its foot."""
from __future__ import annotations

import re
from collections import defaultdict

from .elements import Document, Element

_SEARCH_FROM = 0.85  # share of the page height below which a wrapped footer can start
_DATED_FROM = 0.88  # share of the page height below which a dated footer sits
_BARE_FROM = 0.93  # share of the page height below which a first-page footer without a date sits
_GAP_ABOVE = (-3.0, 6.0)  # pt between the foot of a line above and the top of the line below, for one wrapped footer
_INDENT_TOLERANCE = 3.0
_MIN_CAPITALS_LENGTH = 8

_DATED_END = re.compile(r"(?:\[\d{4}\]\s+NZ[A-Z]+\s+\d+\s*)?\[\d{1,2}\s+\w+\s+\d{4}\]\s*$")
_BARE_CITATION_END = re.compile(r"\[\d{4}\]\s+NZ[A-Z]+\s+\d+\s*$")
_BARE_FILE_NUMBER_END = re.compile(r"\sSC\s*(?:(?:CIV|CRI)\s*)?\d+(?:\s*[&,]\s*\d+)*/\d{2,4}\s*$")
_VERSUS = re.compile(r"\sv(\s|$)", re.I)


def running_footer_span_ids(doc: Document) -> set[int]:
    """`id()` of every span that belongs to a page's running footer."""
    found: set[int] = set()
    by_page: dict[int, list[Element]] = defaultdict(list)
    for element in doc.elements:
        by_page[element.page].append(element)
    for page, elements in by_page.items():
        height = doc.page(page).height
        low = [e for e in elements if e.top >= height * _SEARCH_FROM and e.text.strip()]
        last_top = max((e.top for e in low), default=None)
        for element in low:
            if _is_footer_end(element, height, last_top):
                _add_footer_with_wrapped_lines(element, low, found)
    return found


def _is_footer_end(element: Element, page_height: float, last_top: float | None) -> bool:
    """True when the span ends a footer: a bracketed date in the footer band, or, lower down and on the page's last
    row, a bare citation or file number after a " v " (the first page's footer has no date)."""
    text = element.text.strip()
    dated = element.top >= page_height * _DATED_FROM and bool(_DATED_END.search(text))
    bare = (element.top >= page_height * _BARE_FROM and element.top >= last_top - 1 and _VERSUS.search(text)
            and bool(_BARE_CITATION_END.search(text) or _BARE_FILE_NUMBER_END.search(text)))
    return dated or bare


def _add_footer_with_wrapped_lines(element: Element, low: list[Element], found: set[int]) -> None:
    """Add `element`, then each line wrapped above it, as long as one is found."""
    found.add(id(element))
    current = element
    while (above := _line_above(current, low, found)) is not None:
        found.add(id(above))
        current = above


def _line_above(current: Element, low: list[Element], found: set[int]) -> Element | None:
    return next((o for o in low if id(o) not in found and _wraps_onto(o, current)), None)


def _wraps_onto(upper: Element, lower: Element) -> bool:
    """True when `upper` sits directly over `lower`, at the same indent, and reads as footer text: it has a " v " or
    is a line of capitals."""
    if not (_GAP_ABOVE[0] <= lower.top - upper.bottom <= _GAP_ABOVE[1]) or abs(upper.x0 - lower.x0) >= _INDENT_TOLERANCE:
        return False
    text = upper.text.strip()
    return bool(_VERSUS.search(upper.text)) or (text.isupper() and len(text) > _MIN_CAPITALS_LENGTH)
