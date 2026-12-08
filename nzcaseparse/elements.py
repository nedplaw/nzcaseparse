"""The data structures every stage uses: pages and the text spans printed on them."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

BBox = tuple[float, float, float, float]
"""(x0, top, x1, bottom) in PDF points, measured from the top-left of the page."""


@dataclass
class Element:
    """One span: a run of characters in one font and size on one line."""
    page: int  # 1-based
    bbox: BBox
    text: str
    size: Optional[float] = None
    font: Optional[str] = None
    superscript: Optional[bool] = None
    space_before: Optional[bool] = None  # whitespace was printed at this edge but stripped from `text`
    space_after: Optional[bool] = None   # None means unknown

    @property
    def x0(self) -> float:
        return self.bbox[0]

    @property
    def top(self) -> float:
        return self.bbox[1]

    @property
    def x1(self) -> float:
        return self.bbox[2]

    @property
    def bottom(self) -> float:
        return self.bbox[3]


@dataclass
class Page:
    number: int  # 1-based
    width: float
    height: float
    footnote_rule_top: Optional[float] = None  # y of the rule that opens this page's footnotes, if any


@dataclass
class Document:
    """Everything extracted from one PDF, before any parsing."""
    source: str  # file name, not path
    pages: list[Page]
    elements: list[Element]
    repaired: bool = False  # PyMuPDF rebuilt a damaged file, so the text layer is partial
    numbers_from_images: bool = False  # paragraph numbers were pictures and were numbered by position

    def page_elements(self, page: int) -> list[Element]:
        return [e for e in self.elements if e.page == page]

    def page(self, number: int) -> Page:
        return self.pages[number - 1]


def bbox_union(boxes: list[BBox]) -> BBox:
    """The smallest box covering all of `boxes`."""
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def is_italic(element: Element) -> bool:
    return "ital" in (element.font or "").lower()


def is_bold(element: Element) -> bool:
    return "bold" in (element.font or "").lower()
