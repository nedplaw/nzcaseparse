"""Unnumbered prose before paragraph [1]: the top-level `preamble`."""
from __future__ import annotations

import re

from .body_lines import body_lines
from .calibrate import Thresholds
from .elements import Document, bbox_union
from .layout import Line
from .metadata.roles import ROLE
from .patterns import PARA_MARKER
from .style_runs import bold_runs_json, italic_runs_json
from .verify.geometry import centre_in, tokens
from .verify.ledger_items import collect_items
from .verify.ledger_removed import HEADER_FOOTER_BAND

BLOCK_GAP = 1.5  # line heights of clear space that end a block
MIN_BLOCK_LINES = 2
CAPITALS_SHARE = 0.6  # a line with at least this share of its letters in capitals is not prose
MIN_LETTERS_FOR_CAPITALS = 3
PINPOINT = re.compile(r"\[\d{1,3}\]")
INTITULING = re.compile(r"^(?:BETWEEN|AND|UNDER|IN THE MATTER)\b")
FURNITURE = re.compile(r"^(?:Appendix|Schedule|Table of Contents|Contents|Para\s*No)\b", re.I)
LEADER = re.compile(r"\.{5,}|…{3,}")


def find_preamble(result: dict, doc: Document, thresholds: Thresholds) -> list[dict]:
    """The blocks of unowned prose between the last metadata field printed before paragraph [1] and [1] itself,
    each as `text`, `boxes` and style runs. Empty when there is no numbered paragraph or no metadata above it, and
    when a lost line in the region opens with a paragraph marker (the body is broken there, so none of it is
    preamble)."""
    paragraphs = [p for p in result["paragraphs"] if not p.get("synthetic") and p.get("boxes")]
    if not paragraphs:
        return []
    first = paragraphs[0]["boxes"][0]
    start = (first["page"], first["bbox"][1])
    items = collect_items(result)
    metadata_bottoms = [(page, bbox[3]) for item in items if item.kind == "metadata"
                        for page, bbox in item.boxes if (page, bbox[1]) < start]
    if not metadata_bottoms:
        return []
    owner_boxes = [(page, bbox) for item in items for page, bbox in item.boxes]
    lines = _unowned_lines(doc, thresholds, owner_boxes, floor=max(metadata_bottoms), ceiling=start)
    if any(PARA_MARKER.match(line.text.strip()) for line in lines):
        return []
    return [_block_json(block) for block in _split_blocks(lines) if _is_prose(block)]


def _is_owned(element, owner_boxes) -> bool:
    return any(centre_in(element, element.page, bbox) for page, bbox in owner_boxes if page == element.page)


def _in_header_or_footer(line: Line, doc: Document) -> bool:
    height = doc.page(line.page).height
    return line.bbox[3] <= height * HEADER_FOOTER_BAND or line.bbox[1] >= height * (1 - HEADER_FOOTER_BAND)


def _unowned_lines(doc: Document, thresholds: Thresholds, owner_boxes: list, floor: tuple[int, float],
                   ceiling: tuple[int, float]) -> list[Line]:
    """Body lines strictly between `floor` and `ceiling` (page, y), outside the header and footer bands, whose
    words no output item owns."""
    found = []
    for line in body_lines(doc, thresholds):
        if not (floor < (line.page, line.top) < ceiling) or _in_header_or_footer(line, doc):
            continue
        words = [e for e in line.elements if tokens(e.text)]
        if words and not any(_is_owned(e, owner_boxes) for e in words):
            found.append(line)
    return found


def _split_blocks(lines: list[Line]) -> list[list[Line]]:
    """Runs of lines on one page with no gap over `BLOCK_GAP` line heights between them."""
    blocks: list[list[Line]] = []
    for line in lines:
        previous = blocks[-1][-1] if blocks else None
        height = (previous.bbox[3] - previous.bbox[1]) if previous else 0
        if previous is None or line.page != previous.page or line.top - previous.bbox[3] > height * BLOCK_GAP:
            blocks.append([line])
        else:
            blocks[-1].append(line)
    return blocks


def _is_prose(lines: list[Line]) -> bool:
    """Two lines or more, none with a "[n]", an intituling word, a party role, contents or appendix furniture, a dot
    leader, or mostly capitals."""
    if len(lines) < MIN_BLOCK_LINES:
        return False
    for line in lines:
        text = line.text.strip()
        letters = [c for c in text if c.isalpha()]
        if (PINPOINT.search(text) or INTITULING.match(text) or ROLE.match(text)
                or FURNITURE.match(text) or LEADER.search(text)):
            return False
        if (len(letters) >= MIN_LETTERS_FOR_CAPITALS
                and sum(c.isupper() for c in letters) >= CAPITALS_SHARE * len(letters)):
            return False
    return True


def _block_json(lines: list[Line]) -> dict:
    text = re.sub(r"\s+", " ", " ".join(line.text.strip() for line in lines)).strip()
    elements = [e for line in lines for e in line.elements]
    pages = sorted({line.page for line in lines})
    return {
        "text": text,
        "boxes": [{"page": p, "bbox": [round(v, 2) for v in bbox_union([ln.bbox for ln in lines if ln.page == p])]}
                  for p in pages],
        "italic_runs": italic_runs_json(elements, text),
        "bold_runs": bold_runs_json(elements, text),
    }
