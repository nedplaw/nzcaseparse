"""Finding the horizontal rule that opens a page's footnotes."""
from __future__ import annotations

from typing import Optional

import pymupdf

# Widths are fractions of the page width, so other page sizes work.
_RULE_MIN_WIDTH = 0.15
_RULE_MAX_WIDTH = 0.35
_RULE_MAX_HEIGHT = 2.0  # points; a drawn rule is a printing convention and does not scale with font size
_MARGIN_TOLERANCE = 10.0  # points right of the leftmost text line

_SEPARATOR_MIN_WIDTH = 0.6
_SEPARATOR_BELOW_MAX_RATIO = 0.9  # type under a separator, relative to the page's modal size
_MIN_WORD_CHARS = 5  # a line counts towards the left margin only if it has this many characters


def find_footnote_rule(page: pymupdf.Page) -> Optional[float]:
    """The y-position of this page's footnote rule, or None."""
    width = page.rect.width
    thin = [d["rect"] for d in page.get_drawings() if d["rect"].height <= _RULE_MAX_HEIGHT]
    short = [r for r in thin if width * _RULE_MIN_WIDTH <= r.width <= width * _RULE_MAX_WIDTH]
    left = _left_text_margin(page)
    at_margin = [r for r in short if left is not None and r.x0 <= left + _MARGIN_TOLERANCE]
    candidates = at_margin or short
    if candidates:
        return max(r.y0 for r in candidates)
    wide = [r for r in thin if r.width > width * _SEPARATOR_MIN_WIDTH]
    return _continuation_separator(page, wide)


def _left_text_margin(page: pymupdf.Page) -> Optional[float]:
    """The leftmost x of the page's text lines that carry real words."""
    xs = [
        line["bbox"][0]
        for block in page.get_text("dict")["blocks"]
        for line in block.get("lines", [])
        if len("".join(span["text"] for span in line["spans"]).strip()) >= _MIN_WORD_CHARS
    ]
    return min(xs) if xs else None


def _continuation_separator(page: pymupdf.Page, wide: list[pymupdf.Rect]) -> Optional[float]:
    """The y of the page's lowest full-width rule, if it counts as the
    separator above a footnote carried over from the previous page: not on
    page 1, and everything under it set in smaller type than the page's body."""
    if page.number == 0 or not wide:
        return None
    rule = max(wide, key=lambda r: r.y0)
    size_counts: dict[float, int] = {}
    sizes_below: list[float] = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [s for s in line["spans"] if s["text"].strip()]
            for span in spans:
                size = round(span["size"], 1)
                size_counts[size] = size_counts.get(size, 0) + len(span["text"].strip())
            if spans and line["bbox"][1] >= rule.y0 - 1.0:
                sizes_below.append(max(s["size"] for s in spans))
    if not sizes_below or not size_counts:
        return None
    body_size = max(size_counts, key=size_counts.get)
    if all(size <= body_size * _SEPARATOR_BELOW_MAX_RATIO for size in sizes_below):
        return rule.y0
    return None
