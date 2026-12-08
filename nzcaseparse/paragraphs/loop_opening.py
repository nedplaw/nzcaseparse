"""The tag loop's first look at every printed line: the lines it skips outright, and the line that opens a paragraph."""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..layout import Line
from ..metadata.patterns import TOC_COLUMN_HEADER
from .heading_buffer import HeadingBuffer
from .heading_shape import OrderBanner, line_in_banner
from .loop_context import LoopContext
from .paragraph_marker import opens_paragraph, paragraph_marker_match
from .paragraph_text import append_line
from .records import Paragraph

# The table of contents' own title, alone or with its column header ("Table of Contents Para No").
TOC_TITLE_LINE = re.compile(r"^table\s+of\s+contents(?:\s+para\s*no\.?)?$", re.I)


@dataclass
class Opening:
    """What the loop's first look made of a line. `consumed` is true when nothing more is to be done with the line;
    `paragraph` is then the paragraph the line opened, or None when the line was skipped."""
    consumed: bool
    paragraph: Paragraph | None = None


def read_opening(index: int, context: LoopContext, buffer: HeadingBuffer, current: Paragraph | None) -> Opening:
    """Look at the line at `index`, with `current` the open paragraph (None before the first one opens).

    A line inside the order banner or a suppression banner is skipped before the first paragraph, and a line of
    the contents' furniture or inside a reasons block's header is skipped after it. A line that starts with a
    marker and is a paragraph's number opens a new one. Anything else is left for the front-matter or body
    branch."""
    line = context.lines[index]
    text = line.text
    if current is None and _in_any(line, context.order_banner_boxes):
        return Opening(True)  # captured whole as the order banner; a heading run stays open across it
    if current is None and _in_any(line, context.suppression_banner_boxes):
        buffer.flush()  # before the marker test: a notice can cite a paragraph at the start of a line
        return Opening(True)
    if current is not None and _is_reasons_furniture(line, text, context):
        buffer.flush()
        return Opening(True)
    match = paragraph_marker_match(text, current is not None)
    if match is None or not opens_paragraph(
            context.lines, index, match, current, context.thresholds, context.body_margin):
        return Opening(False)
    buffer.flush()
    buffer.set_following_paragraph(match.group(1))
    paragraph = Paragraph(number=match.group(1), pages=[], boxes=[], text="")
    append_line(paragraph, line, text[match.end():].strip())
    return Opening(True, paragraph)


def _in_any(line: Line, boxes: list[OrderBanner]) -> bool:
    return any(line_in_banner(line, box) for box in boxes)


def _is_reasons_furniture(line: Line, text: str, context: LoopContext) -> bool:
    """True for the contents' title or column header, or a line inside a reasons block's own header ("REASONS",
    "(Given by ...)", "ELIAS CJ"), which the metadata stage holds and which is not text of the paragraph it
    interrupts."""
    return bool(TOC_COLUMN_HEADER.match(text) or TOC_TITLE_LINE.match(text)
                or _in_any(line, context.reasons_header_boxes))
