"""Reading a PDF into a Document of spans."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import pymupdf

from .elements import Document, Element, Page
from .footnote_rule import find_footnote_rule
from .image_numbers import number_image_paragraphs

_SUPERSCRIPT_FLAG = 1  # bit 0 of PyMuPDF's span flags
_MIN_DOUBLED_LENGTH = 6
_GREEK_OMICRON_TONOS_NEXT_TO_LATIN = re.compile(r"(?<=[A-Za-z])ό|ό(?=[A-Za-z])")


def extract_document(pdf_path: str | Path) -> Document:
    """Read every span of every page. Raises if PyMuPDF cannot open the file."""
    pdf = pymupdf.open(pdf_path)
    repaired = pdf.is_repaired
    pages: list[Page] = []
    elements: list[Element] = []
    images: dict[int, list[tuple]] = {}
    for page_number, page in enumerate(pdf, start=1):
        pages.append(Page(number=page_number, width=page.rect.width, height=page.rect.height,
                          footnote_rule_top=find_footnote_rule(page)))
        images[page_number] = [tuple(info["bbox"]) for info in page.get_image_info()]
        for block in page.get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                elements.extend(_line_elements(line, page_number))
    pdf.close()
    return Document(
        source=Path(pdf_path).name,
        pages=pages,
        elements=elements,
        repaired=repaired,
        numbers_from_images=number_image_paragraphs(images, elements),
    )


def undouble(word: str) -> str:
    """Collapse a word whose every letter is doubled, the artefact of a
    synthetic bold ("CCrreeaattiioonn" becomes "Creation")."""
    if word.isalpha() and len(word) >= _MIN_DOUBLED_LENGTH and len(word) % 2 == 0:
        if all(word[i] == word[i + 1] for i in range(0, len(word), 2)):
            return word[0::2]
    return word


def repair_glyphs(text: str) -> str:
    """Replace a Greek omicron with tonos that touches a Latin letter by "ó"."""
    return _GREEK_OMICRON_TONOS_NEXT_TO_LATIN.sub("ó", text)


def _line_elements(line: dict, page_number: int) -> list[Element]:
    """The spans of one physical line. Stripped whitespace is recorded on the
    neighbouring span, and a whitespace-only span is dropped."""
    elements: list[Element] = []
    previous: Optional[Element] = None
    space_pending = False
    for span in line.get("spans", []):
        raw = span.get("text") or ""
        text = repair_glyphs(undouble(raw.strip()))
        if not text:
            if raw and previous is not None:
                previous.space_after = True
            space_pending = space_pending or bool(raw)
            continue
        element = Element(
            page=page_number,
            bbox=tuple(span["bbox"]),
            text=text,
            size=round(span.get("size", 0.0), 2),
            font=span.get("font"),
            superscript=bool(span.get("flags", 0) & _SUPERSCRIPT_FLAG),
            space_before=space_pending or raw[:1].isspace(),
            space_after=raw[-1:].isspace(),
        )
        elements.append(element)
        previous = element
        space_pending = False
    return elements
