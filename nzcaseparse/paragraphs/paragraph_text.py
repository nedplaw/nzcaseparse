"""A paragraph's text, boxes and style runs built up from its member lines."""
from __future__ import annotations

import re

from ..elements import BBox, Element, bbox_union
from ..layout import Line
from ..style_runs import bold_runs_json, italic_runs_json
from ..text import dehyphenate
from .records import MemberLine, Paragraph


def normalize_join(raw_text: str) -> str:
    """Dehyphenate raw member text and collapse whitespace runs to one space. Not stripped: the marker offsets run
    this on a prefix, where only the leading strip is meaningful."""
    return re.sub(r"\s+", " ", dehyphenate(raw_text))


def members_text(members: list[MemberLine]) -> str:
    return normalize_join("\n".join(member.text for member in members)).strip()


def members_boxes(members: list[MemberLine]) -> list[dict]:
    """One union box per page, in the order the pages first appear."""
    boxes: list[dict] = []
    for member in members:
        merge_box(boxes, member.page, member.bbox)
    return boxes


def merge_box(boxes: list[dict], page: int, bbox: BBox) -> None:
    """Add `bbox` to the page's box in `boxes`, or start one."""
    for box in boxes:
        if box["page"] == page:
            box["bbox"] = bbox_union([box["bbox"], bbox])
            return
    boxes.append({"page": page, "bbox": bbox})


def append_line(paragraph: Paragraph, line: Line, text: str, quote_heading: bool = False) -> None:
    """Add a printed line to the paragraph. `text` is what to keep of it (the opening line has its number cut off);
    nothing is added when it is empty. The member keeps all of the line's spans: a paragraph number is never italic or
    bold, so it cannot start a style run."""
    if not text:
        return
    char_start = len(paragraph.raw_text()) + 1 if paragraph.members else 0  # +1: the newline between members
    paragraph.members.append(MemberLine(
        page=line.page, text=text, bbox=line.bbox, char_start=char_start, size=line_size(line.elements),
        quote_heading=quote_heading, elements=list(line.elements)))
    if line.page not in paragraph.pages:
        paragraph.pages.append(line.page)
    merge_box(paragraph.boxes, line.page, line.bbox)


def line_size(elements: list[Element]) -> float | None:
    """The font size that covers the most characters on the line. Not the largest: one body-size ellipsis glyph at
    the start of a quoted line must not make the whole line read as body text."""
    totals: dict[float, int] = {}
    for element in elements:
        if element.size is not None:
            totals[element.size] = totals.get(element.size, 0) + max(len(element.text), 1)
    return max(totals, key=lambda size: totals[size]) if totals else None


def rebuild_geometry(paragraph: Paragraph) -> None:
    """Recompute text, boxes, pages and style runs from the members, after members were removed from the paragraph."""
    paragraph.boxes = members_boxes(paragraph.members)
    paragraph.pages = list(dict.fromkeys(member.page for member in paragraph.members))
    paragraph.text = members_text(paragraph.members)
    spans = [element for member in paragraph.members for element in member.elements]
    paragraph.italic_runs = italic_runs_json(spans, paragraph.text)
    paragraph.bold_runs = bold_runs_json(spans, paragraph.text)
