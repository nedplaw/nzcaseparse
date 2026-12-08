"""What the tag loop knows about the whole document before it reads a line."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..calibrate import Thresholds
from ..elements import Document
from ..layout import Line
from .heading_shape import OrderBanner, SummarySpan


@dataclass
class LoopContext:
    """The document's lines in reading order and what the loop measures them against: the calibrated thresholds,
    the body margin, the table of contents' headings (normalised, and as word lists for a near match) and the
    spans of any summary of reasons. The three box lists are the page and box of the order banner, the suppression
    banners and the reasons blocks' headers, which the metadata stage has already read."""
    doc: Document
    lines: list[Line]
    thresholds: Thresholds
    body_margin: float
    toc_norm_set: set[str]
    summary_spans: list[SummarySpan] | None = None
    toc_word_lists: list[list[str]] = field(default_factory=list)
    order_banner_boxes: list[OrderBanner] = field(default_factory=list)
    suppression_banner_boxes: list[OrderBanner] = field(default_factory=list)
    reasons_header_boxes: list[OrderBanner] = field(default_factory=list)
