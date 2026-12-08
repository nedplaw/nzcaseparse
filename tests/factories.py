"""Builders for synthetic documents, so stage logic can be tested without a PDF.

Layout used throughout: body text is 12pt, apparatus (footnotes, running
heads) is 10pt, in-text superscript markers are 8pt. A4-ish page, in points.
"""
from __future__ import annotations

from dataclasses import replace

from nzcaseparse.elements import Document, Element, Page

BODY = 12.0
APPARATUS = 10.0
MARKER = 8.0
PAGE_W, PAGE_H = 612.0, 792.0

_FONTS = {
    (True, True): "TimesNewRomanPS-BoldItalicMT",
    (False, True): "TimesNewRomanPS-ItalicMT",
    (True, False): "TimesNewRomanPS-BoldMT",
}


def word(text, x0, top, size=BODY, superscript=False, italic=False, bold=False, width=None, page=1) -> Element:
    """One span at (x0, top). Width defaults to half the font size per character."""
    width = width if width is not None else len(text) * size * 0.5
    return Element(page=page, bbox=(x0, top, x0 + width, top + size * 1.15), text=text, size=size,
                   superscript=superscript, font=_FONTS.get((bold, italic)))


def filler_body_words(n=8, top=50, page=1) -> list[Element]:
    """Extra 12pt words, so that calibration finds an unambiguous body size."""
    return [word(f"filler{i}", 100 + i * 60, top, page=page) for i in range(n)]


def make_doc(pages_elements: dict[int, list[Element]], width=PAGE_W, height=PAGE_H) -> Document:
    """`pages_elements` maps page number to its elements. Each element takes
    its page from the key, so callers need not pass `page=`."""
    pages = [Page(number=n, width=width, height=height) for n in sorted(pages_elements)]
    elements = [replace(e, page=n) for n, els in pages_elements.items() for e in els]
    return Document(source="synthetic.pdf", pages=pages, elements=elements)
