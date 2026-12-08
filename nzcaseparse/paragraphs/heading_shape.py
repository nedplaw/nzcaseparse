"""Is a printed line shaped like a section heading, and does it sit where a real one does."""
from __future__ import annotations

import re

from ..elements import BBox, is_bold, is_italic
from ..layout import Line
from ..metadata.order_context import SEPARATOR_LINE
from ..patterns import PARA_MARKER

HEADING_INDENT_TOLERANCE = 25.0  # points; a real heading sits at most this far right of the body margin
HEADING_MAX_LENGTH = 100  # characters

_SENTENCE_END = re.compile(r"[.!]$")

# (page, bounding box) of the order banner, and (start page, start top, end page, end top) of a summary of reasons
OrderBanner = tuple[int, BBox]
SummarySpan = tuple[int, float, int, float]


def body_margin(lines: list[Line]) -> float:
    """The left edge of the leftmost line that opens a numbered paragraph; with none, of the leftmost line."""
    edges = [line.x0 for line in lines if PARA_MARKER.match(line.text)]
    if edges:
        return min(edges)
    return min((line.x0 for line in lines), default=0.0)


def heading_style(line: Line) -> str | None:
    """'bold' or 'italic' when every span on the line has that style; None when the styles are mixed or absent."""
    if not line.elements:
        return None
    if all(is_bold(element) for element in line.elements):
        return "bold"
    if all(is_italic(element) for element in line.elements):
        return "italic"
    return None


def heading_length_ok(line: Line) -> bool:
    """True when the line is short, does not end a sentence and is not a paragraph marker or an underscore rule."""
    text = line.text
    if not text or PARA_MARKER.match(text) or SEPARATOR_LINE.match(text):
        return False
    return len(text) <= HEADING_MAX_LENGTH and not _SENTENCE_END.search(text)


def heading_shape(line: Line) -> str | None:
    """The line's style when it is short, uniformly styled and not sentence-terminated, else None. A quoted
    provision's own sub-heading has this shape too; `is_real_heading` tells the two apart."""
    if not heading_length_ok(line):
        return None
    return heading_style(line)


def is_real_heading(line: Line, margin: float) -> bool:
    """True when the line sits flush at the body margin, not indented as inside a block quote."""
    return line.x0 <= margin + HEADING_INDENT_TOLERANCE


def line_in_banner(line: Line, banner: OrderBanner | None) -> bool:
    """True when the line falls inside the order banner's box on its page. A line starting a point above the box's top
    still counts."""
    if banner is None:
        return False
    page, bbox = banner
    if line.page != page:
        return False
    return line.top < bbox[3] and line.top + 1.0 > bbox[1]


def line_in_summary_of_reasons(line: Line, spans: list[SummarySpan] | None) -> bool:
    """True when the line's position falls inside one of the summary-of-reasons spans (start inclusive, end exclusive)."""
    if not spans:
        return False
    position = (line.page, line.top)
    return any((start_page, start_top) <= position < (end_page, end_top)
               for start_page, start_top, end_page, end_top in spans)
