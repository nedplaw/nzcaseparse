"""The order banner: the operative order printed under the "JUDGMENT OF THE COURT" heading, read line by line."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from ..elements import Document
from ..layout import Line
from ..patterns import PARA_MARKER
from ..style_runs import bold_runs_json, italic_runs_json
from .disposition_heading import find_disposition_heading, set_disposition_heading
from .headings import GIVEN_BY, is_boundary
from .labels import LABEL
from .model import Metadata
from .order_context import (
    SEPARATOR_LINE, OrderContext, is_reasons_heading, order_page_lines, read_order_context, reasons_heading_follows)
from .order_line_tests import footer_line_ids, is_in_body_heading, is_inside_party_block, is_page_furniture
from .order_stops import ends_the_order, marker_line_is_order_text

# The High Court's r 11.5 delivery notice, which follows the heading of a reserved judgment and is never order text.
DELIVERY_NOTICE = re.compile(
    r"^(?:Th(?:is|e)\s+(?:(?:oral|reasons|reserved)\s+)?judgment"
    r"(?:\s+of\s+(?:Associate\s+)?(?:Judge|Justice)\s+[A-Z][\w'’-]+)?\s+(?:was|is)\s+delivered\s+(?:by|on)\b"
    r"|(?:In\s+accordance\s+with|Pursuant\s+to)\s+r(?:ule)?\s*(?:11\.5\b|540\(4\)))", re.I)
# A signature block's "Solicitor:" or "Solicitors/counsel:", which the front-matter label list does not take.
SOLICITOR_LABEL = re.compile(r"^Solicitors?(?:\s*/\s*(?:Counsel|party))?\s*:", re.I)
_LETTERED_ORDER = re.compile(r"^[A-Z](?:\s|$)")

_Action = Literal["skip", "stop", "take"]


@dataclass
class _PageView:
    """What the scan knows about the page it is reading, which does not change from line to line."""
    doc: Document
    md: Metadata
    context: OrderContext
    lines: list[Line]
    reasons_follow: bool

    def __post_init__(self) -> None:
        self.footer_ids = footer_line_ids(self.lines)


@dataclass
class _Banner:
    lines: list[Line] = field(default_factory=list)
    in_marker_list: bool = False  # inside a run of numbered grounds ("... are:" then [1], [2] ...)

    def _is_order_marker_line(self, line: Line, view: _PageView) -> bool:
        """True when a "[n]" line is order text and not the first paragraph. Notes whether a run of grounds has begun."""
        if not view.context.is_supreme_court:
            return False
        previous = self.lines[-1].text if self.lines else None
        if not view.reasons_follow and (
                previous is None or not (self.in_marker_list or marker_line_is_order_text(line.text, previous))):
            return False
        self.in_marker_list = self.in_marker_list or (previous is not None and previous.endswith(":"))
        return True

    def scan_page(self, view: _PageView) -> bool:
        """Add the page's order lines. True when the order ended on this page."""
        for index, line in enumerate(view.lines):
            action = self._action(view, index)
            if action == "stop":
                return True
            if action == "take":
                self.lines.append(line)
        return False

    def _action(self, view: _PageView, index: int) -> _Action:
        line = view.lines[index]
        text = line.text
        if is_page_furniture(line, view.footer_ids):
            return "skip"
        if not self.lines and is_reasons_heading(line) and index + 1 < len(view.lines) \
                and _LETTERED_ORDER.match(view.lines[index + 1].text):
            return "skip"  # a stray REASONS line above the lettered orders
        if _is_not_order_text(view, line):
            return "stop"
        if SEPARATOR_LINE.match(text):
            return "skip" if not self.lines else "stop"  # a rule under the heading itself opens the order
        if is_boundary(text) or ends_the_order(text):
            return "stop"
        if PARA_MARKER.match(text):
            return "take" if self._is_order_marker_line(line, view) else "stop"
        return "take"


def _is_not_order_text(view: _PageView, line: Line) -> bool:
    """True for a line that can only be what follows the order: an attribution, the party list, a delivery notice,
    a label, or the heading of the body."""
    text = line.text
    has_separator = view.context.has_separator
    return bool(
        GIVEN_BY.match(text)
        or is_inside_party_block(view.md, line)
        or (not has_separator and DELIVERY_NOTICE.match(text))
        or (not has_separator and LABEL.match(text)) or SOLICITOR_LABEL.match(text)
        or is_in_body_heading(line, view.context, view.doc.page(line.page).width))


def _without_footnote_markers(lines: list[Line]) -> list[Line]:
    """The lines without raised digits, which are footnote markers and not order text. A line left empty goes."""
    cleaned = [Line(page=line.page, elements=[e for e in line.elements if not _is_raised_digit(e)]) for line in lines]
    return [line for line in cleaned if line.elements]


def _is_raised_digit(element) -> bool:
    return element.superscript is True and element.text.strip().isdigit()


def set_order_banner(doc: Document, md: Metadata, max_pages: int = 5) -> None:
    """Set `order_banner` (with its italic and bold runs) and `disposition_heading`.

    The order runs from the line after the "JUDGMENT OF THE COURT" heading to whatever ends it, and may carry on to
    the next page. With no order the field is unverified."""
    context = read_order_context(doc, md, max_pages)
    banner = _Banner()
    heading: Line | None = None
    reasons_follow = False
    for page in doc.pages[:max_pages]:
        lines = order_page_lines(doc, page)
        if heading is None:
            found = find_disposition_heading(lines)
            if found is None:
                continue
            heading = found.line
            lines = lines[found.next_index:]
            reasons_follow = reasons_heading_follows(doc, lines, page.number, max_pages)
        if banner.scan_page(_PageView(doc, md, context, lines, reasons_follow)):
            break
    order_lines = _without_footnote_markers(banner.lines)
    text = re.sub(r"\s+", " ", " ".join(line.text for line in order_lines)).strip()
    elements = [element for line in order_lines for element in line.elements]
    md.set("order_banner", text or None, order_lines or None,
           italic_runs=italic_runs_json(elements, text), bold_runs=bold_runs_json(elements, text))
    set_disposition_heading(md, heading)
