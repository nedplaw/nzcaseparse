"""Facts about a whole document that the order-banner scan needs before it reads a line: whether it prints a rule
under its order, where its paragraphs start, which court it is, and which page lines to read."""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass

from ..elements import Document, Page
from ..layout import Line, group_lines
from ..patterns import PARA_MARKER
from .headings import is_boundary
from .model import Metadata

SEPARATOR_LINE = re.compile(r"^_{10,}$")
_SUPREME_COURT = re.compile(r"SUPREME\s*COURT", re.I)
_COURT_OF_APPEAL = re.compile(r"COURT\s*OF\s*APPEAL", re.I)
_APPARATUS_MARGIN = 1.0  # points above the footnote rule within which a line still counts as under it
_BODY_SIZE_SHARE = 0.95  # a line under the rule is body text, not a footnote, at this share of the page's median


@dataclass(frozen=True)
class OrderContext:
    has_separator: bool  # a drawn rule of underscores sits before the first numbered paragraph
    body_margin: float | None  # left edge of the leftmost "[n]" paragraph; read only when there is no rule
    is_supreme_court: bool
    is_court_of_appeal: bool


def read_order_context(doc: Document, md: Metadata, max_pages: int = 5) -> OrderContext:
    """The context of the first `max_pages` pages, with the court taken from `md`."""
    has_separator = _prints_separator_before_first_paragraph(doc, max_pages)
    court = md.fields.get("court")
    court_text = str(court.value) if court else ""
    return OrderContext(
        has_separator=has_separator,
        body_margin=None if has_separator else _leftmost_paragraph_marker(doc, max_pages),
        is_supreme_court=bool(_SUPREME_COURT.search(court_text)),
        is_court_of_appeal=bool(_COURT_OF_APPEAL.search(court_text)),
    )


def _prints_separator_before_first_paragraph(doc: Document, max_pages: int) -> bool:
    """Only the front-matter window counts: a rule above a signature at the end of a short judgment does not."""
    for page in doc.pages[:max_pages]:
        for line in _non_blank_lines(doc, page):
            if PARA_MARKER.match(line.text):
                return False
            if SEPARATOR_LINE.match(line.text):
                return True
    return False


def _leftmost_paragraph_marker(doc: Document, max_pages: int) -> float | None:
    edges = [line.x0 for page in doc.pages[:max_pages] for line in _non_blank_lines(doc, page)
             if PARA_MARKER.match(line.text)]
    return min(edges) if edges else None


def _non_blank_lines(doc: Document, page: Page) -> list[Line]:
    return [line for line in group_lines(doc.page_elements(page.number)) if line.text]


def order_page_lines(doc: Document, page: Page) -> list[Line]:
    """The page's non-blank lines, without the footnotes under its footnote rule.

    A line under the rule stays if it is set at body size: a rule can sit above order text."""
    lines = _non_blank_lines(doc, page)
    if page.footnote_rule_top is None:
        return lines
    body = statistics.median([_line_size(line) for line in lines] or [0.0])
    return [line for line in lines
            if line.top < page.footnote_rule_top - _APPARATUS_MARGIN or _line_size(line) >= _BODY_SIZE_SHARE * body]


def _line_size(line: Line) -> float:
    return max((element.size or 0.0) for element in line.elements)


def is_reasons_heading(line: Line) -> bool:
    return is_boundary(line.text) and line.text.upper().startswith("REASONS")


def reasons_heading_follows(doc: Document, scan_lines: list[Line], page_number: int, max_pages: int = 5) -> bool:
    """True when a "REASONS" heading is among `scan_lines` or anywhere on the later pages of the window.

    Numbered paragraphs only begin after that heading, so a "[n]" line reached before it is order text."""
    return any(is_reasons_heading(line) for line in scan_lines) or any(
        is_reasons_heading(line)
        for later in doc.pages[:max_pages] if later.number > page_number
        for line in _non_blank_lines(doc, later))
