"""Tests on one line that the order-banner scan makes: page furniture, a line inside the party list, and a line
that is the heading of the body and not order text."""
from __future__ import annotations

import re

from ..footer_lines import FOOTER_SIGNATURE, REGISTRY_FOOTER, match_footer_run
from ..layout import Line
from .model import Metadata
from .order_context import OrderContext

_HEADING_INDENT_TOLERANCE = 25.0  # points right of the body margin within which a line is flush with it
_HEADING_MAX_LENGTH = 100
_WRAPPED_LINE_GAP = 95.0  # a Court of Appeal line ending within this many points of the right edge ran on and wrapped
_SENTENCE_END = re.compile(r"[.!]$")


def footer_line_ids(page_lines: list[Line]) -> set[int]:
    """The `id` of each line in the page's running footer, which can wrap over several lines."""
    match = match_footer_run(page_lines)
    return {id(line) for line in match[0]} if match else set()


def is_page_furniture(line: Line, footer_ids: set[int]) -> bool:
    """True for a line of the running footer: in the page's footer run, or a one-line footer by itself, or the
    pre-2013 footer that prints the registry number and date."""
    return id(line) in footer_ids or bool(FOOTER_SIGNATURE.search(line.text)) or bool(REGISTRY_FOOTER.search(line.text))


def is_inside_party_block(md: Metadata, line: Line) -> bool:
    """True when the centre of `line` is inside one of the boxes of the `parties` field."""
    parties = md.fields.get("parties")
    if parties is None:
        return False
    centre_x = (line.bbox[0] + line.bbox[2]) / 2
    centre_y = (line.bbox[1] + line.bbox[3]) / 2
    return any(
        box["page"] == line.page and box["bbox"][0] <= centre_x <= box["bbox"][2]
        and box["bbox"][1] <= centre_y <= box["bbox"][3]
        for box in parties.boxes)


def is_in_body_heading(line: Line, context: OrderContext, page_width: float) -> bool:
    """True for a line shaped like a heading of the body ("Introduction"): bold throughout, flush with the body
    margin, short, not ending a sentence and not opening in lower case.

    Never in the Supreme Court. In the Court of Appeal the line must also stop short of the right margin and not end
    in a colon, since a bold order wraps to the margin and a list of orders opens with a colon."""
    if context.body_margin is None or context.is_supreme_court:
        return False
    text = line.text
    if not (line.x0 <= context.body_margin + _HEADING_INDENT_TOLERANCE and line.is_bold
            and not _SENTENCE_END.search(text) and len(text) <= _HEADING_MAX_LENGTH
            and not text[:1].islower()):
        return False
    if context.is_court_of_appeal:
        return page_width - line.bbox[2] > _WRAPPED_LINE_GAP and not text.endswith(":")
    return True
